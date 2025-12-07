import pandas as pd
import numpy as np
from scripts.utils import ProcessArgs
import time
from typing import Literal


def pandas_etl(args: ProcessArgs, engine: Literal[None, "pyarrow"], cow: bool = False):

    pd.set_option("mode.copy_on_write", cow)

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
    )
    df.columns = [c.lower() for c in df.columns]

    # Auxiliares
    cnae = pd.read_csv(
        args.filepaths["cnae"],
        sep=";",
        encoding="iso-8859-1",
        usecols=args.columns["cnae"],
        dtype=args.dtypes["cnae"],  # type: ignore
    )

    mun = pd.read_csv(
        args.filepaths["municipios"],
        sep=";",
        encoding="iso-8859-1",
        usecols=args.columns["municipios"],
        dtype=args.dtypes["municipios"],  # type: ignore
    )

    t1 = time.time()

    # 2. Transformações
    df["rendimento_dezembro"] = df["rem_dez_r$"]

    df["numero_funcionarios"] = (
        df["tamestab"].astype(str).replace(args.replace["tamestab"]).astype("category")
    )

    df["escolaridade"] = (
        df["gr_instrucao"]
        .astype(str)
        .replace(args.replace["gr_instrucao"])
        .astype("category")
    )

    cnae["cod_classe"] = (
        cnae["cod_classe"].str.replace(r"[.-]", "", regex=True).astype("int32")
    )
    mun["cod_ibge"] = (mun["cod_ibge"] // 10).astype("int32")

    df = pd.merge(df, cnae, left_on="clas_cnae_20", right_on="cod_classe", how="left")

    condicoes = [
        (df["clas_cnae_20"] == 977) & (df["denom_classe"].isnull()),
        (df["clas_cnae_20"] == 999) & (df["denom_classe"].isnull()),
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

    df_final = df[cols_finais]

    t2 = time.time()

    return df_final, (t1 - t0), (t2 - t1)
