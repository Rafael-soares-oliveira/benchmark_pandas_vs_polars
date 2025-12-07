# 📊 Benchmark e ETL: Pandas vs Polars

Este projeto implementa um pipeline de Engenharia de Dados (ETL) para processamento de arquivos massivos de vínculos empregatícios (~30 milhões de registros), comparando performance e uso de memória entre as bibliotecas `Pandas (Moderno vs Legacy)` e `Polars`.

O objetivo é demonstrar estratégias de otimização de memória, processamento distribuído local e a viabilidade do uso de Polars em ambientes com recursos limitados (Docker/Cloud).

## 📂 Estrutura do Projeto

```plaintext
├── data/                       # Arquivos de entrada (CSV)
│
├── scripts/                    # Scripts de execução dos testes
│   ├── pandas_benchmark.py     # Lógica de transformação Pandas
│   ├── polars_eager.py         # Lógica Polars In-Memory
│   ├── polars_lazy.py          # Lógica Polars Streaming
│   └── utils.py                # Utilitários (Config, Dataclasses)
│
├── pandas_benchmark.py         # Benchmark das funções Pandas
├── polars_benchmark.py         # Benchmark das funções Polars
└── pyproject.toml              # Dependências
```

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

## 🛠️ Tecnologias e Otimizações

#### 1. Polars Lazy (`scan_csv` + `streaming`)

Utiliza o `Query Optimizer` do Polars. O arquivo não é lido inteiramente para a RAM. Em vez disso, o Polars cria um grafo de execução e processa os dados em `chunks`, descartando o que já foi processado.

- **Vantagem**: Permite processar arquivos maiores que a memória RAM disponível.

#### 2. Polars Eager (`read_csv`)

Carrega todo o dataset na memória usando paralelismo multithread.

- **Vantagem**: Velocidade bruta máxima em máquinas com memória abundante.

#### 3. Pandas

Implementação de "Best Practices" modernas do Pandas 2.0:

- **Engine**:
  - **PyArrow**: Utiliza o motor `C++` do Apache Arrow para leitura multithread. Faz parsing em paralelo usando threads, aproveitando a infraestrutura do Arrow para alta performance e integração com formatos colunares. Ideal para grandes volumes de dados. O overhead de inicializar o `PyArrow` não compensa em datasets tão pequenos e é necessário ter a biblioteca `Pyarrow` instalada.

  - **C / Python (default)**: O Pandas usa `c` por padrão, mas se pedir algo que o parser não suporta, o Pandas utiliza automaticamente o `python`.
    - **C**: Utiliza o parser em `C` interno do Pandas, otimizado para velocidade. Lê os dados linha a linha em baixo nível, usando rotinas implementadas em `C` para dividir colunas, intepretar tipos e aplicar regras de parsing. É rápido, mas menos flexível em casos complexos.
    - **Python**: Utiliza o parser puro em `Python`, mais flexível porém mais lento. Permite parsing de casos mais complicados (como delimitadores irregulares, linhas malformadas ou lógica customizada), mas sacrifica desempenho em arquivos grandes.
 
- **Copy-on-Write (CoW)**: Ativado via `pd.set_option("mode.copy_on_write", True)`. Evita que o Pandas duplique arrays inteiros na memória ao fazer fatiamentos ou renomeações, essencial para reduzir o pico de RAM.
- **Dtype Backend**:
  - **Numpy (default)**: Strings são objetos em Python (pesados/lentos). Inteiros não aceitam nulos (viram float).
  - **PyArrow Backend**: Strings são `UTF-8` compactas. Inteiros são `int32[pyarrow]` e aceitam nulos sem conversão, economizando memória e evitando erros em joins.
- **Tipagem Eficiente**: Uso de `int32` ao invés de `int64` e `category` ao invés de `string` para reduzir drasticamente o footprint de memória.

## 🚀 Resultados do Benchmark

O teste foi realizado processando um arquivo CSV de ~30 milhões de linhas.

### 1. Pandas

Testamos 4 configurações variando o `engine` e o gerenciamento de memória `copy_on_write`.

| engine | copy_on_write | dtype_backend | tempo_total_medio | tempo_leitura | tempo_transform | mem_pico_medio_MB |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| pyarrow | True | numpy_nullable | 23.78 | 5.08 | 16.37 | 5880.2 |
| pyarrow | True | pyarrow| 23.98 | 4.65 | 17.06 | 3512.92 |
| pyarrow | False | pyarrow| 25.69 | 4.6  | 18.85 | 4370.69 |
| pyarrow | False | numpy_nullable | 28.88 | 5.44 | 19.09 | 3653.28 |
| None | True | pyarrow | 31.85 | 12.2  | 17.35 | 2303.52 |
| None | False | pyarrow| 36.82 | 13.52 | 19.78 | 4579.84 |
| None | True  | numpy_nullable |  40.84 | 13.74 | 27.26 | 2425.16 |
| None | False | numpy_nullable |  43.77 | 13.5  | 26.84 | 4726.6 |
---

**Insights**: O benchmark mostra que o uso do engine `PyArrow` é claramente mais eficiente para grandes arquivos CSV, reduzindo o tempo de leitura quase pela metade em comparação ao parser padrão do Pandas. Além disso, ativa o `copy-on-write` traz ganhos consistentes nas transformações, evitando cópias desnecessárias. Já a escolha do `dtype_backend` influencia diretamente no consumo de memória: com `pyarrow`, o pico de uso cai cerca de 40% em relação ao `numpy_nullable`, sem comprometer a performance. Em termos práticos, a configuração mais equilibrada é `engine="pyarrow" + copy_on_write=True + dtype_backend="pyarrow"`, que combina velocidade e menor uso de memória.



### 2. Polars

Comparação entre execução imediata `Eager Execution` e execução preguiçosa `Lazy Execution`.

| strategy | tempo_total_medio | tempo_leitura | tempo_transform | mem_pico_medio_MB |
| :---: | :---: | :---: | :---: | :---: |
| Polars Eager | 11.6 | 1.74 | 6.93 | 4564.24 |
| Polars Lazy (Streaming) | 12.37 | 0.0 | 8.29 | 1217.09 |
---

**Insights**: O benchmark mostra um trade-off claro entre velocidade e uso de memória. No modo `Eager`, o tempo total é ligeiramente menor, já que a leitura e as transformações são executadas de forma direta, mas isso vem acompanhado de um consumo elevado de memória, ultrapassando `4.5GB`. Já o modo `Lazy Streaming` distribui o custo da leitura dentro das transformações, resultando em um tempo total um pouco maior, porém com um pico de memória muito mais baixo, em torno de `1.2GB`. Na prática, isso significa que o `Eager` é mais indicado quando há abundância de memória e a prioridade é desempenho imediato, enquanto o `Lazy Streaming` se destaca em cenários de grandes volumes de dados ou ambientes com restrição de recursos, oferecendo quase a mesma velocidade com uma economia significativa de memória.

## 🎯 Conclusão executiva

- Se a prioridade é velocidade absoluta: use `Polars Eager`.
- Se a prioridade é eficiência de memória e escalabilidade: use `Polars Lazy Streaming`.
- Se precisa ficar no ecossistema Pandas: escolha `PyArrow + CoW`, mas saiba que ainda será significativamente mais lento que Polars.

