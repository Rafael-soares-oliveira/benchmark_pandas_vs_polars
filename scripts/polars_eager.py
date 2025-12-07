import polars as pl
from scripts.utils import ProcessArgs
import time


def polars_eager(args: ProcessArgs) -> tuple[pl.DataFrame, float, float]:

    # 1. Leitura EAGER (read_csv)
    # Carrega o arquivo inteiro na memória RAM imediatamente
    t0 = time.time()
    df = pl.read_csv(
        args.filepaths["vinculos"],
        separator=";",
        decimal_comma=True,
        columns=args.columns["vinculos"],
        schema_overrides=args.dtypes["vinculos"],  # type: ignore
    )

    # Normalização de nomes
    df.columns = [c.lower() for c in df.columns]

    # Leitura Auxiliares
    df_cnae = pl.read_csv(
        args.filepaths["cnae"],
        separator=";",
        columns=args.columns["cnae"],
        schema_overrides=args.dtypes["cnae"],  # type: ignore
    )
    df_cnae.columns = [c.lower() for c in df_cnae.columns]

    df_mun = pl.read_csv(
        args.filepaths["municipios"],
        separator=";",
        columns=args.columns["municipios"],
        schema_overrides=args.dtypes["municipios"],  # type: ignore
    )
    df_mun.columns = [c.lower() for c in df_mun.columns]

    t1 = time.time()

    # 2. Transformações (In-Memory)
    df = df.with_columns(
        pl.col("rem_dez_r$").alias("rendimento_dezembro"),
        pl.col("tamestab")
        .cast(pl.String)
        .replace(args.replace["tamestab"])
        .alias("numero_funcionarios"),
        pl.col("gr_instrucao")
        .cast(pl.String)
        .replace(args.replace["gr_instrucao"])
        .alias("escolaridade"),
    )

    df_cnae = df_cnae.with_columns(
        pl.col("cod_classe").str.replace_all(r"[.-]", "").cast(pl.Int32)
    )
    df_mun = df_mun.with_columns(
        (pl.col("cod_ibge") // 10).cast(pl.Int32).alias("cod_ibge")
    )

    # 3. Joins
    df = df.join(df_cnae, left_on="clas_cnae_20", right_on="cod_classe", how="left")

    df = df.with_columns(
        pl.when((pl.col("clas_cnae_20") == 977) & pl.col("denom_classe").is_null())
        .then(pl.lit("Atividades de serviços pessoais não especificadas anteriormente"))
        .when((pl.col("clas_cnae_20") == 999) & pl.col("denom_classe").is_null())
        .then(pl.lit("Atividade não classificada"))
        .otherwise(pl.col("denom_classe"))
        .alias("denom_classe")
    )

    df = df.join(df_mun, left_on="municipio", right_on="cod_ibge", how="left")

    # Select Final
    # rename e select em etapas separadas para clareza
    df = df.rename({"municipio_right": "municipios"})

    t2 = time.time()

    df_final = df.select(
        [
            "ano",
            "rendimento_dezembro",
            "numero_funcionarios",
            "escolaridade",
            "denom_classe",
            "municipios",
        ]
    )

    return df_final, (t1 - t0), (t2 - t1)
