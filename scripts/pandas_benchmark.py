import pandas as pd
import numpy as np
from scripts.utils import ProcessArgs
import time
from typing import Literal


def pandas_etl(
    args: ProcessArgs,
    engine: Literal[None, "pyarrow"],
    dtype_backend: Literal["numpy_nullable", "pyarrow"],
    cow: bool = False,
):

    pd.set_option("mode.copy_on_write", cow)

    # Define o tipo alvo dinamicamente
    if dtype_backend == "pyarrow":
        type_int32 = "int32[pyarrow]"
    else:
        type_int32 = "Int32"

    # 1. Leitura
    t0 = time.time()

    df = pd.read_csv(
        args.filepaths["vinculos"],
        sep=";",
        encoding="iso-8859-1",
        usecols=args.columns["vinculos"],
        dtype=args.dtypes["vinculos"],  # type: ignore
        decimal=",",
        engine=engine,
        dtype_backend=dtype_backend,
    )

    # Auxiliares
    cnae = pd.read_csv(
        args.filepaths["cnae"],
        sep=";",
        encoding="iso-8859-1",
        usecols=args.columns["cnae"],
        dtype=args.dtypes["cnae"],  # type: ignore
        engine=engine,
        dtype_backend=dtype_backend,
    )

    mun = pd.read_csv(
        args.filepaths["municipios"],
        sep=";",
        encoding="iso-8859-1",
        usecols=args.columns["municipios"],
        dtype=args.dtypes["municipios"],  # type: ignore
        engine=engine,
        dtype_backend=dtype_backend,
    )

    t1 = time.time()

    # 2. Transformações
    df.columns = [c.lower() for c in df.columns]
    df = df.rename(
        columns={
            "rem_dez_r$": "rendimento_dezembro",
            "tamestab": "numero_funcionarios",
            "gr_instrucao": "escolaridade",
            "clas_cnae_20": "cod_classe",
        }
    )

    df["numero_funcionarios"] = (
        df["numero_funcionarios"].map(args.replace["tamestab"]).astype("category")
    )

    df["escolaridade"] = (
        df["escolaridade"].map(args.replace["gr_instrucao"]).astype("category")
    )

    cnae["cod_classe"] = (
        cnae["cod_classe"].str.replace(r"[.-]", "", regex=True).astype(type_int32)
    )
    mun["cod_ibge"] = (mun["cod_ibge"] // 10).astype(type_int32)

    df["cod_classe"] = df["cod_classe"].astype(type_int32)
    df["municipio"] = df["municipio"].astype(type_int32)

    df = pd.merge(df, cnae, on="cod_classe", how="left")

    condicoes = [
        (df["cod_classe"] == 977) & (df["denom_classe"].isnull()),
        (df["cod_classe"] == 999) & (df["denom_classe"].isnull()),
    ]
    escolhas = [
        "Atividades de serviços pessoais não especificadas anteriormente",
        "Atividade não classificada",
    ]
    df["denom_classe"] = np.select(condicoes, escolhas, default=df["denom_classe"])

    df["denom_classe"] = df["denom_classe"].astype("category")

    df = pd.merge(df, mun, left_on="municipio", right_on="cod_ibge", how="left")

    df = df.rename(columns={"municipio_y": "municipios"})
    cols_finais = [
        "ano",
        "rendimento_dezembro",
        "numero_funcionarios",
        "escolaridade",
        "denom_classe",
        "municipios",
    ]

    df = df[cols_finais]

    t2 = time.time()

    return df, (t1 - t0), (t2 - t1)
