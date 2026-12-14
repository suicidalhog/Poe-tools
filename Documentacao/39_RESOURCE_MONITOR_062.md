# 39 | Telemetria leve e memória de busca — 0.62-dev

## Uso

Em Diagnóstico, clique **Medir recursos**, depois **Medir recursos (2 s)**. A janela não inicia monitoramento sozinha; uma nova medição só ocorre por ação explícita. Fechar cancela o callback e não grava histórico. A janela é única. A CPU usa a diferença de tempo de processo dividida pelo tempo monotônico (100% equivale a um núcleo lógico). RSS no Linux e working set no Windows medem memória residente, não alocação total. O espaço livre é do volume onde ficam os dados do overlay. Linux usa `/proc/self/io` read_bytes/write_bytes; Windows usa GetProcessIoCounters, incluindo I/O que pode não ser disco. Falhas de leitura aparecem como indisponível. Não se deduz GPU, FPS, atividade do jogo, desgaste de SSD ou frametime. Nenhuma informação é transmitida.

## Polling por demanda

Receitas, sequência, CLI de crafting e ofertas locais só agendam uma consulta da fila após admissão do worker. O timer não continua depois da entrega, e o fechamento cancela callback e sinaliza cancelamento. O painel de metas preserva sua invalidação visual de contexto, mas consulta a cada 1 s em repouso (antes: 100 ms); durante cálculo, 100 ms. A primeira entrega após começar pode esperar até um segundo. Não é um monitor de todo o aplicativo.

## Solver adaptativo

`BranchCache` mantém até 128 entradas LRU e até 2048 ramos armazenados. Um pool maior continua calculável, mas não é retido no cache. Limites de transições são conferidos antes de ampliar a lista, e os estados descartados são liberados antes de propagar materiais na DAG escolhida. A busca mantém as mesmas Fractions, pesos, condições de terminal e política, não aproxima probabilidades. Uma busca grande pode repetir um cálculo de pool após expulsão e alcançar o limite de tempo; nenhuma política parcial é apresentada. Limite de ramos não é limite absoluto de RAM: o catálogo e demais estruturas do solver continuam em memória.

## Reproduzir o benchmark

No diretório do aplicativo, `python -B benchmark_adaptive_memory.py`. Para a base anterior execute o mesmo script com o código 0.61 no caminho de importação. Carga sintética: 12 mods, horizonte 3, 1055 estados, 5480 transições. Resultados (uma execução por versão):

| Métrica | 0.61 | 0.62 |
|---|---:|---:|
| Pico rastreado em Python (bytes) | 1183064 | 698376 |
| Tempo sem tracemalloc (s) | 0.096 | 0.077 |
| Probabilidade exata | 2/25 | 2/25 |

Hash SHA-256 da representação completa imutável da solução nas duas versões: `aaacb1e733fa6d73620f0829d46286aaa1fbc84f29b2aa015762928de8f2cf09`. Redução observada de 40,97% de alocações rastreadas; não equivale à RAM total, ganho de FPS ou desempenho em catálogo real. Tempo varia entre execuções. O monitor Windows precisa de validação física.
