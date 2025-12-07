# 📊 Benchmark e ETL: Pandas vs Polars

Este projeto implementa um pipeline de Engenharia de Dados (ETL) para processamento de arquivos massivos de vínculos empregatícios (~30 milhões de registros), comparando performance e uso de memória entre as bibliotecas `Pandas` e `Polars`.

O objetivo é demonstrar estratégias de otimização de memória, processamento distribuído local e a viabilidade do uso de Polars em ambientes com recursos limitados (Docker/Cloud).

## 🔬 Metodologia de Teste

Para diminuir os ruídos de outros processos do sistema operacional, o benchmark seguiu um protocolo rigoroso de controle de variáveis:

### 1. Protocolo de Execução

- **Warm-up**: Antes de iniciar as medições oficiais, o script realiza uma leitura preliminar de 1.000 linhas do arquivo. Isso garante que o CSV esteja carregado no `Page Cache` do Sistema Operacional, nivelando o terreno para todas as estratégias (evitando que a primeira sofra penalidades de `Cold Start`).
- **Garbage Collection (GC)**: Entre cada execução de estratégia, forçamos uma limpeza completa de memória (`gc.collect()`) seguida de uma pausa (`time.sleep(1)`). Isso assegura que resíduos de memória do teste anterior não inflacionem a medição do teste atual.
- **Repetições Estatísticas**: Cada estratégia é executada **3 vezes**. Os valores apresentados na tabela final são a média aritmética dessas execuções, diluindo possíveis interferências momentâneas do CPU.

### 2. Monitoramento de Recursos

Utilizamos a biblioteca `memory_profiler` para realizar uma amostragem contínua do processo Python:

- **Amostragem**: A cada 0.1 segundos.
- **Cálculo de Pico de Memória**: O valor reportado não é o uso total da máquina, mas sim o impacto do script.
  - **Fórmula**: `Máximo Atingido - Memória Base (antes da função)`.

### 3. Definição de Métricas de Tempo

O cronômetro foi segmentado para isolar gargalos:

- **Tempo de Leitura (Load)**: Tempo gasto para carregar os dados do disco e parsear para a memória RAM.
  - **Nota**: No `Polars Lazy`, este tempo é próximo de zero (0.0s), pois a leitura é postergada até a ação de `collect`.
- **Tempo de Transformação**: Tempo gasto aplicando regras de negócio (Cast, Joins, Filtros e Replace).
- **Tempo Total**: A soma de leitura + transformação.

## 🚀 Resultados do Benchmark

O teste foi realizado processando um arquivo CSV de ~30 milhões de linhas.

### 📝 Resumo Executivo
| Biblioteca | Estratégia | Tempo Total | Pico de Memória | Veredito |
| --- | --- | --- | --- | --- |
| Polars | Eager (In-Memory) | 25.35s | 4.74 GB | Mais Rápido. Ideal para máquinas com RAM sobrando. |
| Polars | Lazy (Streaming) | 41.86s | 3.26 GB | Mais Eficiente. A escolha segura para produção/containers. |
| Pandas | PyArrow + CoW | 69.86s | 3.87 GB | Melhor configuração para Pandas. 2.7x mais lento que Polars Eager. |
| Pandas | Padrão (Legacy) | 84.96s | 5.80 GB | Lento e pesado. Evitar em Big Data. |

---
---

### 📝 Detalhamento Técnico

#### 1. Pandas

Testamos 4 configurações variando o `engine` e o gerenciamento de memória `copy_on_write`.

**Insight**: O uso do engine `pyarrow` triplica a velociadade de leitura, igualando-se ao Polars. O `Copy-on-Write` é crucial para reduzir o consumo de memória pela metade ao usar PyArrow.

| Engine | Copy-on-Write (CoW) | Tempo Leitura | Tempo Transf. | Tempo Total | Memória (MB) |
| --- | --- | --- | --- | --- | --- |
| PyArrow | True (Ativado) | 3.97s | 64.09s | 69.86s | 3.871 |
| PyArrow | False (Desativado) | 4.55s | 70.52s | 78.19s | 7.983 |
| Standard | False (Desativado) | 12.63s| 67.91s | 83.45s | 5.806 |
| Standard | True (Ativado)| 12.81s | 74.16s | 84.96s | 3.846 |

#### 2. Polars

Comparação entre execução imediata `Eager Execution` e execução preguiçosa `Lazy Execution`.

**Insight**: No modo Lazy, a leitura é adiada até o momento da transformação (`collect`), por isso o tempo de leitura aparece zerado e é contabilizado na transformação. O modo **Lazy** economizou **1.5 GB de RAM** comparado ao **Eager**.

| Estratégia | Tempo Leitura | Tempo Transf. | Tempo Total | Memória (MB) |
| --- | --- | --- | --- | --- |
| Eager| 3.98s | 37.30s | 25.35s | 4.742 |
| Lazy | 0.00s* | 61.43s | 41.86s | 3.264 |

---

## 🛠️ Tecnologias e Otimizações

#### 1. Polars Lazy (`scan_csv` + `streaming`)

Utiliza o `Query Optimizer` do Polars. O arquivo não é lido inteiramente para a RAM. Em vez disso, o Polars cria um grafo de execução e processa os dados em "chunks", descartando o que já foi processado.

- **Vantagem**: Permite processar arquivos maiores que a memória RAM disponível.

#### 2. Polars Eager (`read_csv`)

Carrega todo o dataset na memória usando paralelismo multithread.

- **Vantagem**: Velocidade bruta máxima em máquninas com memória abundante.

#### 3. Pandas Otimizado

Implementação de "Best Practices" modernas do Pandas 2.0:

- **PyArrow Engine**: Utiliza o motor C++ do Apache Arrow para leitura multithread.
- **Copy-on-Write (CoW)**: Evita duplicação defensiva de dados na memória.
- **Tipagem Eficiente**: Uso de `int32` ao invés de `int64` e `category` ao invés de `string` para reduzir drasticamente o footprint de memória.

## 📂 Estrutura do Projeto

```plaintext
├── data/                   # Arquivos de entrada (CSV)
│
├── scripts/                # Scripts de execução dos testes
│   ├── pandas_etl.py       # Lógica de transformação Pandas
│   ├── polars_eager.py     # Lógica Polars In-Memory
│   ├── polars_lazy.py      # Lógica Polars Streaming
│   └── utils.py            # Utilitários (Config, Dataclasses)
│
├── pandas_benchmark.py     # Benchmark das funções Pandas
├── pandas_benchmark.py     # Benchmark das funções Polars
└── pyproject.toml          # Dependências
```
