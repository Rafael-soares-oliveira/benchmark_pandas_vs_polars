import polars as pl
from scripts.utils import ProcessArgs
import time


def polars_eager(args: ProcessArgs) -> tuple[pl.DataFrame, float, float]:

    # 1. SETUP e LEITURA (Carrega tudo na RAM)
    t0 = time.time()

    # --- Leitura Fato (Vinculos) ---
    df = pl.read_csv(
        args.filepaths["vinculos"],
        separator=";",
        decimal_comma=True,
        columns=args.columns["vinculos"],
        schema_overrides=args.dtypes["vinculos"],  # type: ignore
    )

    # --- Leitura Auxiliares ---
    df_cnae = pl.read_csv(
        args.filepaths["cnae"],
        separator=";",
        columns=args.columns["cnae"],
        schema_overrides=args.dtypes["cnae"],  # type: ignore
    )

    df_mun = pl.read_csv(
        args.filepaths["municipios"],
        separator=";",
        columns=args.columns["municipios"],
        schema_overrides=args.dtypes["municipios"],  # type: ignore
    )

    t1 = time.time()

    # 2. TRANSFORMAÇÕES (In-Memory)

    # Normalização imediata para minúsculo
    df.columns = [c.lower() for c in df.columns]

    # Prepara dicionários
    map_tamestab = args.replace["tamestab"]
    map_escolaridade = args.replace["gr_instrucao"]

    # Processamento Vetorial
    df = df.with_columns(
        pl.col("rem_dez_r$").alias("rendimento_dezembro"),
        pl.col("tamestab")
        .replace(map_tamestab)
        .cast(pl.Categorical)
        .alias("numero_funcionarios"),
        pl.col("gr_instrucao")
        .replace(map_escolaridade)
        .cast(pl.Categorical)
        .alias("escolaridade"),
        # Tipagem estrita para Join
        pl.col("clas_cnae_20").cast(pl.Int32),
        pl.col("municipio").cast(pl.Int32),
    )

    # Limpeza Auxiliares
    df_cnae = df_cnae.select(
        pl.col("cod_classe").str.replace_all(r"[.-]", "").cast(pl.Int32),
        pl.col("denom_classe"),
    )

    # Preparação Municípios (Renomear 'municipio' para evitar colisão no join)
    df_mun = df_mun.select(
        (pl.col("cod_ibge") // 10).cast(pl.Int32).alias("cod_ibge"),
        pl.col("municipio").alias("nome_municipio"),
    )

    # 3. JOINS
    df = df.join(df_cnae, left_on="clas_cnae_20", right_on="cod_classe", how="left")

    # Lógica Condicional
    # No Polars Eager, isso aloca memória nova para a coluna resultante
    df = df.with_columns(
        pl.when((pl.col("clas_cnae_20") == 977) & pl.col("denom_classe").is_null())
        .then(pl.lit("Atividades de serviços pessoais não especificadas anteriormente"))
        .when((pl.col("clas_cnae_20") == 999) & pl.col("denom_classe").is_null())
        .then(pl.lit("Atividade não classificada"))
        .otherwise(pl.col("denom_classe"))
        .cast(pl.Categorical)  # Otimização de RAM
        .alias("denom_classe")
    )

    df = df.join(df_mun, left_on="municipio", right_on="cod_ibge", how="left")

    # 4. SELEÇÃO FINAL
    cols_finais = [
        "ano",
        "rendimento_dezembro",
        "numero_funcionarios",
        "escolaridade",
        "denom_classe",
        "nome_municipio",
    ]

    df_final = df.select(cols_finais)

    t2 = time.time()

    return df_final, (t1 - t0), (t2 - t1)
