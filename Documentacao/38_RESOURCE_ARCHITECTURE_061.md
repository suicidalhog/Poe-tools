# 38 | Arquitetura de recursos e Gaming — 0.61-dev

## Gaming (sessão)

Na barra superior, marque **Gaming**. A opção temporária não é gravada como perfil de desempenho e não modifica as autorizações já configuradas. Durante a sessão, sincronizações automáticas de catálogos e preços e consultas periódicas OAuth não iniciam. Operações já iniciadas podem terminar; as solicitações manuais continuam disponíveis, sujeitas ao slot de workers. O monitor local opt-in de Client.txt continua ativo quando já autorizado, com intervalo maior (pode perder transições em logs muito intensos; desative Gaming para splits). Ao desmarcar, a política de aparência/desempenho persistida volta a valer e as sincronizações retomam no tick normal. Não altera GPU, CPU, driver, processos do jogo, plano de energia ou serviços do sistema.

| Parâmetro | Gaming |
|---|---:|
| Poll ocioso | 750 ms |
| Poll ativo | 150 ms |
| Autosave | 120 s |
| Leitura local de log ativa | 7,5 s |
| Tick auxiliar inativo | 15 s |
| Animação da roleta | desabilitada |

O polling ativo permite entregar resultados; o ocioso pode introduzir atraso de até 750 ms em eventos de hotkey/fila (além da carga da UI). Salvar explicitamente continua imediato. Timers de Companion/log já agendados podem rodar uma vez com o intervalo anterior. Paletas, fonte e fixação da v0.60 seguem funcionando. A opção é desligada na próxima abertura.

## Limite de concorrência

`task_gate.TaskGate` admite **um worker pesado por sessão**, sem fila oculta e sem iniciar uma thread por clique rejeitado. Integrações: Data Hub (sincronização/busca/OAuth), CLI principal e lote de builds, metas/estoque, receitas e sequência de crafting, CLI de crafting, importação de ofertas locais, feed de builds e análise de inventário. Rotinas automáticas pulam o tick se houver operação em curso; solicitações explícitas mostram o nome da tarefa atual e precisam ser repetidas após conclusão/cancelamento. Não preempta um worker em execução; não é uma garantia de limite global de CPU ou RAM. O slot é liberado em `finally` mesmo após exceção e em falha na inicialização da thread. Antes de iniciar o worker na thread principal, há uma coleta explícita de ciclos Python: corrige a regressão observada ao destruir/reabrir diálogos Tk e evita que variáveis Tk já abandonadas sejam finalizadas por alocações do worker. Não desabilita GC automático, não garante eliminar todos os problemas Tk em outras rotas e adiciona custo no início de cada operação, não no repouso. O smoke 059 que falhou na primeira regressão foi repetido com sucesso após a correção. Hotkeys, IPC de WebView e renderização nativa não compartilham o slot; cálculos síncronos existentes ainda podem alocar memória. O cache versionado e retry DNS recusam ações concorrentes para evitar bloquear a interface esperando a trava do Data Hub. O diálogo de confirmação libera os dados da primeira inspeção antes de reler o arquivo; o hash continua sendo verificado na seleção. A busca descarta resultados quando jogo/perfil, geração, tipo de catálogo ou texto da consulta mudaram.

## Cache e hashing de catálogos

- `json_stream.chunks`: codifica registros em lotes de até aproximadamente 64 KiB, mantendo a serialização compacta do JSON, escape Unicode, ordem e regras numéricas da biblioteca padrão; registros individualmente grandes ainda podem alocar buffers maiores. A rotina usa profundidade limitada (não é um parser incremental).
- `datahub.Cache.write`: compacta gzip diretamente para arquivo temporário com limite de conteúdo descompactado de 26 MiB, `fsync`, substituição atômica e remoção do temporário em falha. Não mantém o JSON e gzip completos simultaneamente em RAM. Cache da versão anterior continua legível. Mesma política de retenção de 96 MiB compactados; não exclui dados pessoais. Escrita inválida/erro antes de replace preserva o cache anterior.
- `craft_intelligence.catalogs` calcula o SHA-256 canônico por partes, preservando o hash anterior. `equipment_source.inspect` verifica tamanho e hash da reserialização canônica, sem criar uma segunda cópia completa do JSON. Mantém verificação de chaves duplicadas, origem, contagem, patch e manifesto. A validação real continua pendente; não se relaxam release gates. A leitura ainda materializa o JSON, assim como os solvers; não confundir com redução de pico total do aplicativo.
- Sincronização de vários catálogos solta a referência anterior após montar a linha de resumo, antes de baixar o próximo. Sem cache residente extra de objetos Python e sem nova dependência.

## Benchmark reproduzível

No diretório do código, execute `python -B benchmark_catalog_memory.py --records 20000`. Para comparar com 0.60, a partir da pasta da versão anterior execute `python -B -c "exec(open(r'/caminho/benchmark_catalog_memory.py',encoding='utf-8').read())"`. Mesma carga sintética, mesmo ambiente, sem paralelismo. O teste usa 20.000 registros, valida leitura de volta, mede uma gravação com tracemalloc e outra sem instrumentação. O valor é pico **adicional rastreado de alocações Python**, exclui estrutura de entrada, RSS, buffers nativos, processo do jogo e SSD físico. A compactação streaming troca menor pico por mais trabalho de encoding por registro. Compare tempos sem tracemalloc, que afeta a execução.

| Métrica | 0.60 | 0.61 |
|---|---:|---:|
| JSON | 9.495.623 B | 9.495.623 B |
| Gzip | 253.133 B | 253.133 B |
| Pico adicional rastreado | 18.992.301 B | 516.955 B |
| Gravação sem instrumentação | 108,0 ms | 152,1 ms |

Rodada local: ~97,3% menor pico rastreado, ~41% maior tempo de gravação. Não implica redução equivalente de RSS, GPU, FPS ou desgaste de SSD; bytes compactados iguais. Em cache hit e autosave inalterado, as melhorias anteriores permanecem. Não testado com catálogos reais completos.

## Pendências

Reproduzir uso de RAM/CPU/GPU/frametime durante jogo real, armazenamento físico e Windows; medir picos da leitura e dos solvers, adicionar telemetria opt-in e medir suas próprias despesas; reduzir callbacks de diálogos quando ociosos, avaliar índice persistente de catálogos sem perda de integridade. Retomar mercado autorizado e crafting especial. DNS externo, motores e mercado reais continuam pendentes. Nenhuma alteração em RELEASE_GATES.json.
