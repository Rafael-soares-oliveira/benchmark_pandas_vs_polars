import polars as pl
import time
from scripts.utils import ProcessArgs


def polars_lazy(args: ProcessArgs) -> tuple[pl.DataFrame, float, float]:

    # 1. Definição do Grafo (Setup)
    t0 = time.time()

    # Gera expressões: pl.col("ANO").alias("ano"), pl.col("MUNICIPIO").alias("municipio")...
    cols_vinculos = [pl.col(c).alias(c.lower()) for c in args.columns["vinculos"]]

    lf = pl.scan_csv(
        args.filepaths["vinculos"],
        separator=";",
        decimal_comma=True,
        schema_overrides=args.dtypes["vinculos"],  # type: ignore
    ).select(cols_vinculos)

    # --- LEITURA AUXILIARES ---
    lf_cnae = pl.scan_csv(
        args.filepaths["cnae"],
        separator=";",
        schema_overrides=args.dtypes["cnae"],  # type: ignore
    )

    lf_mun = pl.scan_csv(
        args.filepaths["municipios"],
        separator=";",
        schema_overrides=args.dtypes["municipios"],  # type: ignore
    )

    t1 = time.time()

    # Prepara dicionários
    map_tamestab = args.replace["tamestab"]
    map_escolaridade = args.replace["gr_instrucao"]

    # 3. Transformações na Tabela Fato
    lf = lf.with_columns(
        pl.col("rem_dez_r$").alias("rendimento_dezembro"),
        pl.col("tamestab")
        .replace(map_tamestab)
        .cast(pl.Categorical)
        .alias("numero_funcionarios"),
        pl.col("gr_instrucao")
        .replace(map_escolaridade)
        .cast(pl.Categorical)
        .alias("escolaridade"),
        pl.col("clas_cnae_20").cast(pl.Int32),
        pl.col("municipio").cast(pl.Int32),
    )

    # 4. Limpeza e Preparação das Auxiliares
    lf_cnae = lf_cnae.select(
        pl.col("cod_classe").str.replace_all(r"[.-]", "").cast(pl.Int32),
        pl.col("denom_classe"),
    )

    lf_mun = lf_mun.select(
        (pl.col("cod_ibge") // 10).cast(pl.Int32).alias("cod_ibge"),
        pl.col("municipio").alias("nome_municipio"),
    )

    # 5. Joins
    lf = lf.join(lf_cnae, left_on="clas_cnae_20", right_on="cod_classe", how="left")

    # Lógica Condicional (Case When)
    lf = lf.with_columns(
        pl.when((pl.col("clas_cnae_20") == 977) & pl.col("denom_classe").is_null())
        .then(pl.lit("Atividades de serviços pessoais não especificadas anteriormente"))
        .when((pl.col("clas_cnae_20") == 999) & pl.col("denom_classe").is_null())
        .then(pl.lit("Atividade não classificada"))
        .otherwise(pl.col("denom_classe"))
        .cast(pl.Categorical)  # Otimização de memória
        .alias("denom_classe")
    )

    lf = lf.join(lf_mun, left_on="municipio", right_on="cod_ibge", how="left")

    # 6. Seleção Final
    cols_finais = [
        "ano",
        "rendimento_dezembro",
        "numero_funcionarios",
        "escolaridade",
        "denom_classe",
        "nome_municipio",
    ]

    lf = lf.select(cols_finais)

    # 7. Materialização (Ação Real)
    # O engine streaming processa em chunks, permitindo lidar com dados maiores que a RAM
    df_final = lf.collect(engine="streaming")

    t2 = time.time()

    return df_final, (t1 - t0), (t2 - t1)
