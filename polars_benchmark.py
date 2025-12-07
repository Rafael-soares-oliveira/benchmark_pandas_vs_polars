import time
import gc
import polars as pl
import pandas as pd
from memory_profiler import memory_usage

# Importa suas funções de ETL já criadas anteriormente
# Assumindo que elas retornam: (df, tempo_leitura, tempo_transformacao)
from scripts.polars_eager import polars_eager
from scripts.polars_lazy import polars_lazy
from scripts.utils import ProcessArgs, CONFIG


def benchmark_polars(args: ProcessArgs, n_repeats: int = 3):
    resultados = []

    # Definimos as estratégias a serem testadas
    # Tupla: (Nome da Estratégia, Função a executar)
    strategies = [
        ("Polars Eager", polars_eager),
        ("Polars Lazy (Streaming)", polars_lazy),
    ]

    # 1. WARM-UP (Aquecimento)
    # Importante para carregar as bibliotecas do Polars e cache de disco
    print(">>> Realizando Warm-up (Polars)...")
    try:
        # Leitura simples de poucas linhas
        pl.read_csv(
            args.filepaths["vinculos"], separator=";", n_rows=1000, ignore_errors=True
        )
    except Exception:
        pass

    for strategy_name, func_etl in strategies:
        print(f"\n--- Testando: {strategy_name} ---")

        tempos_totais = []
        picos_memoria = []

        # Executa N vezes para diluir ruído
        for i in range(n_repeats):
            # Limpeza pré-execução
            gc.collect()
            time.sleep(1)

            # Snapshot Baseline (Memória antes de começar)
            mem_base = memory_usage(-1, interval=0.1, timeout=1)[0]

            start_time = time.time()

            # Execução Monitorada
            # A função func_etl deve retornar (df, t_load, t_trans)
            mem_series, (df, t_load, t_trans) = memory_usage(
                (func_etl, (args,), {}),  # type: ignore
                interval=0.1,
                timeout=None,
                retval=True,
            )

            end_time = time.time()

            # Cálculo do Pico Real (Máximo atingido - Baseline)
            pico_real = max(mem_series) - mem_base
            tempos_totais.append(end_time - start_time)
            picos_memoria.append(pico_real)

            # Coletamos detalhes da última rodada
            if i == n_repeats - 1:
                linhas = (
                    df.height
                )  # Polars usa .height, não len() (embora len funcione)
                final_t_load = t_load
                final_t_trans = t_trans

                # Força limpeza
                del df
                gc.collect()

        # Calcula Médias
        avg_time = sum(tempos_totais) / n_repeats
        avg_peak = sum(picos_memoria) / n_repeats

        print(f"   -> Média Tempo: {avg_time:.2f}s | Média RAM: {avg_peak:.2f} MB")

        resultados.append(
            {
                "strategy": strategy_name,
                "tempo_total_medio": round(avg_time, 2),
                "tempo_leitura_ultimo": round(final_t_load, 2),
                "tempo_transform_ultimo": round(final_t_trans, 2),
                "mem_pico_medio_MB": round(avg_peak, 2),
                "num_linhas": linhas,
            }
        )

    df_resultados = pd.DataFrame(resultados)

    # Ordena pelo mais rápido
    return df_resultados.sort_values("tempo_total_medio")


# Exemplo de uso:
if __name__ == "__main__":
    # Certifique-se de passar os dtypes corretos para o Polars no CONFIG
    # Se CONFIG["dtypes_polars"] não existir, crie ou use o genérico se compatível
    args_polars = ProcessArgs(
        filepaths=CONFIG["filepaths"],
        columns=CONFIG["columns"],
        dtypes=CONFIG["dtypes_polars"],  # <--- Importante: Tipos Polars
        replace=CONFIG["replace"],
    )

    df_resultados = benchmark_polars(args_polars)
    print("\n=== RESULTADOS POLARS ===")
    print(df_resultados)

    df_resultados.to_csv("benchmark_polars.csv", index=False)
