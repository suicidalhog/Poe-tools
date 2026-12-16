# Wraeclast 0.73-dev — Desktop

Auditoria de compatibilidade do catálogo por estado hipotético e por até 24 classes, sem odds, fontes extras ou alteração de catálogos. O motor estrito e auditoria compartilham a mesma avaliação de elegibilidade. Relatórios mostram a quantidade de candidatos positivamente ponderados com flag essence ausente/inválida, entradas inválidas e amostras limitadas; o peso conhecido é parcial quando bloqueado. Painel Craft Pool: botão Auditar catálogo, worker compartilhado, descarte por contexto/cancelamento. CLI --audit/--audit-matrix e CI público auditam ambos os jogos com o mesmo cache. 970 testes unitários locais aprovados (11 adicionais); CI do commit 62ece6d: 9/9 jobs aprovados (regressão, GUI Windows/Linux, pacotes e probe); artefato público 16987172855. PoE1: 11/11 classes compatíveis, 41336 mods com flag booleana. PoE2: 20/20 classes bloqueadas, 18697/18697 mods sem flag. O exportador PoE2 omite o campo, o modelo usa None e a serialização compacta exclui campos não definidos/nulos; não autoriza assumir false. Nenhuma inferência automática de flag. A compatibilidade real do PoE2 ainda não foi certificada; sete gates intactos; Android não modificado.

# Wraeclast 0.72-dev — Desktop

Anoint/Instill: catálogo local declarado, receitas de amuleto, ordem preservada, materiais agregados e custo por histórico coerente; ausência de preço explícita. Interface nativa sob demanda. Novo empacotador por manifesto e CI Windows/Linux com testes da cópia extraída e artefatos. CI 0.71 aprovado; CI inicial 0.72: 8 jobs aprovados (4 regressão, 2 interface e 2 empacotamento), 955 testes na extração Linux. Regressões gráficas locais: 60/60, incluindo SQLite na nova tela. Nova revisão acrescenta smoke ao CI e consulta pública independente; nenhum gate liberado. Sem catálogo real de receitas, motor externo ou gameplay certificado; sete gates preservados. Android intacto. Consulta real: seis catálogos públicos recebidos; cenário PoE1 executado; cenário PoE2 falhou por flag essence ausente. Correção conservadora no pool: valida flag somente para resultado elegível com peso positivo, sem presumir valor. 959 testes locais aprovados; nova consulta requerida.

# Wraeclast 0.71-dev — Desktop

Gaming adaptativo na fila principal: 750 ms inicial, após 8 ciclos vazios 1000 ms (Windows/visível), 2000 ms (Linux oculto), 150 ms se trabalho detectado. Reset ao receber mensagens, detectar trabalho, reabrir painel ou mudar preferências/modo. Client.txt tem timer apenas enquanto ativo; pausa cancela imediatamente. Sem persistência adicional, captura de jogo ou monitor de sistema. 947 testes locais, 8 smokes direcionados e backend fixture aprovados; CI 0.70 seis jobs aprovados. Hardware e gates pendentes.

# Wraeclast 0.70-dev — Desktop

Memória gráfica dedicada/compartilhada WDDM no Windows via CIM/PowerShell do sistema, sob demanda, timeout 8 s, sem dependência pip ou monitoramento residente. Sem utilização/capacidade WDDM; nome LUID, não inferir modelo. NVIDIA opcional não deve ser somada a WDDM. CI desktop migra checkout v5 e setup-python v6 para Node.js 24; Android intacto. Hardware físico e sete gates ainda pendentes.

# Wraeclast 0.69-dev — Desktop

GPU/VRAM sob demanda em Diagnóstico: Linux AMDGPU sysfs e NVIDIA opcional via nvidia-smi instalado, em ambos os sistemas. Sem captura residente, nenhuma dependência obrigatória, um worker compartilhado, timeout NVIDIA de 5 s. Valores ausentes explícitos; dispositivo inteiro, não jogo/overlay isolado. Windows AMD/Intel e hardware real pendentes. CI 0.68: seis jobs aprovados. 929 testes locais, smoke gráfico 069 e backend simulado aprovados. Android preservado; sete gates abertos.

# Wraeclast 0.68-dev — Desktop

Performance Advisor offline: compara duas capturas de um fluxo válido, mesmo executável/métrica/alvo; variações relativas de FPS, P50/P95/P99, 1% low e diferenças em pontos percentuais acima do orçamento. Avisos de amostra curta, inválidos e contagens díspares. Worker compartilhado, cancelável, sem coleta em background. 919 testes locais. Correção 0.67 ainda não publicada no início da rodada; CI Windows 3.13 deve validar ambas. Android preservado; sete gates abertos.

# Wraeclast 0.67-dev — Desktop

Correção de portabilidade do frametime: assinaturas de caminho e descritor comparadas separadamente, reabertura para verificar identidade pelo mesmo método. CI v0.66: 5/6 jobs passaram; Windows Python 3.13 falhou com falso positivo de arquivo alterado. Modo --safe-window desliga topmost no painel/compacto, impede WebView, preserva preferência de pin; log de eventos Map/Unmap/Destroy deduplicado e limitado a 40 por janela, sem polling. --logs informa caminho efetivo. 911 testes locais, cinco smokes e backend aprovados. KDE/Wayland físico e sete gates ainda pendentes. Android inalterado.

# Wraeclast 0.66-dev — Desktop

Importação offline de CSV PresentMon ou contrato genérico por frame, limites 32 MiB / 500 mil linhas / 16 fluxos, métricas separadas por processo e swapchain, orçamento de FPS, percentis exatos e 1% low definido. Worker compartilhado, cancelamento e polling somente ativo. 13 testes novos; smoke nativo 066. CI 0.65: seis jobs aprovados. Captura física, GPU/VRAM e sete gates permanecem pendentes; Android preservado.

# Wraeclast 0.65-dev — Desktop

Busca local ordinária com memo LRU de até 16 resultados, orçamento estimado de 256 KiB, sem retenção do catálogo ou persistência adicional. Revalidação por assinatura stat; consultas novas e pacotes versionados continuam validação completa. 10 testes novos; smoke 065 e benchmark no guia 42. CI da v0.64: seis jobs aprovados. Android preservado. Sete gates abertos.

# Wraeclast 0.64-dev — Desktop

Revalidação HTTP 304 por sidecar atômico vinculado à assinatura de arquivo; não modifica dados nem fetched, não aceita 304 sem validador, preserva cache anterior e aplica backoff em falha de disco ou substituição externa. Cache antigo permanece legível. Manutenção após gravação tolera falhas de remoção e elimina sidecars órfãos. Backup de perfis em blocos de 64 KiB preserva validação, limite, assinatura e troca atômica. 12 testes novos. Benchmark sintético e trade-off no guia 41. Nenhuma alteração Android. Sete gates permanecem abertos.

# Atualização de compatibilidade — 0.63-dev CI

Repositório dedicado publicado em https://github.com/suicidalhog/Poe-tools. Primeiro CI do commit `8d4b29e8fc0f3b000580ed390731a0fb3fc4df95`: Ubuntu 3.11 e 3.13 e GUI nativa Windows/Ubuntu aprovados; regressão Windows detectou teste de Wayland dependente do host, leitura de JSON sem UTF-8 explícito e intervalo monotônico nulo em duas amostras consecutivas (Python 3.11). Corrigidos os três testes sem alterar a lógica de produção; adicionado teste da sessão Windows. O novo lote será avaliado pelo Actions. Sete gates permanecem inalterados.

# Estado atual — Wraeclast 0.63-dev

Entrega Linux: preflight sem rede, modo `--teste` isolado, validação de metadados do cache, guia de retorno, publicador opcional privado por padrão. GitHub sem repositório dedicado; criação não disponível no conector. Sete gates abertos; catálogos reais, mercado, motores e gameplay pendentes.

# Estado atual — Wraeclast 0.62-dev

Monitor de recursos sob demanda (CPU do processo, RAM residente/working set, I/O atribuído, espaço do volume de dados; GPU/frametime indisponíveis), janela única e cancelamento de amostra ao fechar. Quatro diálogos usam polling exclusivamente enquanto há worker; metas de crafting preservam verificação de contexto com intervalo ocioso de 1 s e não repetem avisos. Solver adaptativo: cache LRU limitado a 128 estados de pool e 2048 entradas de ramos, limite verificado antes de expandir a lista de transições, descarte de estados não alcançáveis antes do cálculo de materiais. Benchmark sintético de 12 afixos, 1055 estados e 5480 transições: pico rastreado de 1183064 para 698376 bytes, mesmo resultado exato. Não representa RSS total nem jogo. Sem dependências novas. Veja guia 39.

Bloqueios: catálogos reais, preços, motores, Windows, GPU, SSD físico e gameplay continuam pendentes. Próximos blocos: indexação persistente com invalidação segura, redução de revalidações de cache/CPU e I/O, telemetria GPU/frametime via fontes permitidas, organização de módulos e retorno às receitas especiais e mercado. Sete gates preservados.

## Histórico imediato

### Wraeclast 0.61-dev

Implementado: Gaming temporário (polling ocioso 750 ms, pausa de auto-sync e OAuth, log mais espaçado, roleta sem animações); gate de um worker pesado para Data Hub, CLI, crafting, ofertas, feed e inventário, sem fila acumulada; descarte de resultado de busca fora do contexto. Cache gzip com encoding por registros e escrita atômica; SHA-256 canônico por partes; validação versionada sem segunda serialização completa em memória. Cache anterior legível. Preserva preferências, roleta e todo o código da 0.60. 11 novos testes, smoke 061 e benchmark sintético documentados no guia 38; pico adicional rastreado caiu de 18.99 MB para 0.52 MB, tempo de gravação subiu de 108 para 152 ms. Não representa RSS total, FPS, GPU ou SSD físico. O slot não controla cálculos síncronos, hotkeys ou IPC WebView.

Bloqueios: DNS externo ainda indisponível para catálogos completos, preços e motores reais pendentes, Windows e gameplay não certificados. Próximos passos: telemetria opt-in, redução de leitura e picos de solvers, callbacks ociosos de diálogos, catálogos reais de crafting e economia. Sete gates preservados byte a byte. Ver TEST_REPORT_061.json e guia 38.

## Histórico imediato

# Estado atual — Wraeclast 0.60-dev

Implementado: revisão de arquitetura nativa, módulos de diálogo importados sob demanda, modos Econômico/Equilibrado/Responsivo, paletas Wraeclast/Grafite/Alto contraste, fonte principal 9–13, fixação persistente, animação opcional, fila adaptativa limitada a 64 mensagens por callback, cronômetro de campanha somente ativo, monitor e HUD com frequência adaptativa, pausa DNS por host com retry explícito sem limpar backoff HTTP, histórico undo limitado e resetado nas substituições programáticas. Armazenamento com snapshot estrutural (strings imutáveis compartilhadas), comparação sem releitura ou serialização quando inalterado, gravação compacta com backup atômico e proteção best-effort contra alterações externas. Modo leve existente integra modo Econômico e pausa explicitamente auto-sync/log. Hotkeys Windows aguardam mensagens com timeout de 500 ms (não validadas no Windows). 12 testes novos e smoke 060. Guia 37; roadmap 22 preservado.

Bloqueios: catálogo completo real ainda não validado (DNS de ambiente), mercados/motores reais, Windows e gameplay pendentes. Não há benchmark físico de GPU/SSD/FPS. Próximas prioridades: fonte de economia autorizada, receitas especiais e otimização de memória/picos no processamento de catálogos reais, empacotamento e validação Windows/Linux. Sete gates permanecem abertos byte a byte. Consulte TEST_REPORT_060.json.

Histórico imediato: v0.59 introduziu seleção de bases/mods RePoE por commit/patch declarado e validação de integridade; probabilidades continuam condicionais ao modelo ordinário.
