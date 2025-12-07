from scripts.pandas_benchmark import pandas_etl
from scripts.utils import ProcessArgs, CONFIG
import pandas as pd
import itertools
import gc
from memory_profiler import memory_usage
import time


def benchmark_pandas(args: ProcessArgs, n_repeats: int = 3):
    resultados = []
    engines = [None, "pyarrow"]
    cows = [False, True]

    # 1. WARM-UP (Aquecimento)
    # Lê o arquivo uma vez sem salvar métricas para garantir que o SO colocou o CSV em cache
    print(">>> Realizando Warm-up (carregando cache do SO)...")
    try:
        # Executa uma leitura simples
        pd.read_csv(args.filepaths["vinculos"], nrows=1000)
    except Exception:
        pass

    for engine, cow in itertools.product(engines, cows):
        print(f"\n--- Testando: Engine={engine} | CoW={cow} ---")

        tempos_totais = []
        picos_memoria = []

        # Executa N vezes para diluir ruído
        for i in range(n_repeats):
            # Limpeza pré-execução
            gc.collect()
            time.sleep(1)  # Deixa a CPU esfriar

            # Snapshot Baseline (Antes de começar)
            mem_base = memory_usage(-1, interval=0.1, timeout=1)[0]

            start_time = time.time()

            # Execução Monitorada
            mem_series, (df, t_load, t_trans) = memory_usage(
                (pandas_etl, (args, engine, cow), {}),  # type: ignore
                interval=0.1,
                timeout=None,
                retval=True,
            )

            end_time = time.time()

            # Métricas desta rodada
            pico_real = max(mem_series) - mem_base
            tempos_totais.append(end_time - start_time)
            picos_memoria.append(pico_real)

            # Só precisamos dos detalhes da última rodada para o relatório
            if i == n_repeats - 1:
                linhas = len(df)
                final_t_load = t_load
                final_t_trans = t_trans

                # Força limpeza do DF da memória
                del df
                gc.collect()

        # Calcula Médias
        avg_time = sum(tempos_totais) / n_repeats
        avg_peak = sum(picos_memoria) / n_repeats

        print(f"   -> Média Tempo: {avg_time:.2f}s | Média RAM: {avg_peak:.2f} MB")

        resultados.append(
            {
                "engine": str(engine),  # str para evitar erro no sort se for None
                "copy_on_write": cow,
                "tempo_total_medio": round(avg_time, 2),
                "tempo_leitura_ultimo": round(
                    final_t_load, 2
                ),  # Leitura costuma ser estável
                "tempo_transform_ultimo": round(final_t_trans, 2),
                "mem_pico_medio_MB": round(avg_peak, 2),
                "num_linhas": linhas,
            }
        )

    df_resultados = pd.DataFrame(resultados)

    return df_resultados.sort_values("tempo_total_medio")


# Exemplo de uso:
if __name__ == "__main__":
    args_pandas = ProcessArgs(
        filepaths=CONFIG["filepaths"],
        columns=CONFIG["columns"],
        dtypes=CONFIG["dtypes_pandas"],
        replace=CONFIG["replace"],
    )
    df_resultados = benchmark_pandas(args_pandas)
    print(df_resultados)

    # Opcional: salvar em CSV para análise posterior
    df_resultados.to_csv("benchmark_pandas.csv", index=False)
