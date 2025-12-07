import polars as pl
from scripts.utils import ProcessArgs
import time


def polars_lazy(args: ProcessArgs) -> tuple[pl.DataFrame, float, float]:

    # 1. Definição do Plano de Execução (LazyFrame)
    # Nenhuma leitura acontece aqui. Apenas montamos o grafo de execução.
    t0 = time.time()
    lf = pl.scan_csv(
        args.filepaths["vinculos"],
        separator=";",
        decimal_comma=True,
        schema_overrides=args.dtypes["vinculos"],  # type: ignore
    )

    # Seleção de colunas (Projection Pushdown)
    # Convertemos as colunas de entrada para minúsculo para bater com o rename acima
    lf = lf.rename({c: c.lower() for c in lf.collect_schema().names()})
    target_cols = [c.lower() for c in args.columns["vinculos"]]
    lf = lf.select(target_cols)

    # 2. Leitura Lazy das Tabelas Auxiliares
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

    # 3. Transformações
    lf = lf.with_columns(
        pl.col("rem_dez_r$").alias("rendimento_dezembro"),
        # Cast para String é necessário pois as chaves do args.config são strings ("2", "3")
        pl.col("tamestab")
        .cast(pl.String)
        .replace(args.replace["tamestab"])  # Mapeamento via dicionário
        .alias("numero_funcionarios"),
        pl.col("gr_instrucao")
        .cast(pl.String)
        .replace(args.replace["gr_instrucao"])
        .alias("escolaridade"),
    )

    # Limpeza auxiliares
    lf_cnae = lf_cnae.with_columns(
        pl.col("cod_classe").str.replace_all(r"[.-]", "").cast(pl.Int32)
    )
    lf_mun = lf_mun.with_columns(
        (pl.col("cod_ibge") // 10).cast(pl.Int32).alias("cod_ibge")
    )

    # 4. Joins
    lf = lf.join(lf_cnae, left_on="clas_cnae_20", right_on="cod_classe", how="left")

    # Lógica Condicional (Case When)
    lf = lf.with_columns(
        pl.when((pl.col("clas_cnae_20") == 977) & pl.col("denom_classe").is_null())
        .then(pl.lit("Atividades de serviços pessoais não especificadas anteriormente"))
        .when((pl.col("clas_cnae_20") == 999) & pl.col("denom_classe").is_null())
        .then(pl.lit("Atividade não classificada"))
        .otherwise(pl.col("denom_classe"))
        .alias("denom_classe")
    )

    lf = lf.join(lf_mun, left_on="municipio", right_on="cod_ibge", how="left")

    # Select e Rename Final
    cols_finais = [
        "ano",
        "rendimento_dezembro",
        "numero_funcionarios",
        "escolaridade",
        "denom_classe",
        "municipio_right",
    ]
    lf = lf.select(cols_finais).rename({"municipio_right": "municipios"})

    # 5. Materialização (Streaming)
    # Aqui a mágica acontece: processa em chunks para não estourar a RAM
    df_final = lf.collect(engine="streaming")

    t2 = time.time()

    return df_final, (t1 - t0), (t2 - t1)
