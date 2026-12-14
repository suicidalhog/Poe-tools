# 37 | Arquitetura, desempenho e personalização — 0.60-dev

## Uso

Na barra superior, abra **Aparência / desempenho**. A preferência é global à instalação e persistida em `profiles.json` no campo `appearance`. O modo antigo **Modo leve**, em Companion, também passa a selecionar Econômico e pausa explicitamente as futuras sincronizações automáticas, OAuth periódico e leitura local do log. Operações já iniciadas podem terminar. O painel principal e o overlay compacto continuam nativos; WebView é opcional e não é iniciado por uma troca de aparência.

| Modo | Fila ociosa | Fila ativa (CLI/Data Hub/fila não vazia) | Autosave | Log ativo | Tick ocioso HUD/log | Animação roleta |
|---|---:|---:|---:|---:|---:|---|
| Econômico | 500 ms | 150 ms | 120 s | 5 s | 10 s | desligada |
| Equilibrado (padrão) | 250 ms | 100 ms | 60 s | 2,5 s | 5 s | opcional |
| Responsivo | 100 ms | 100 ms | 30 s | 2,5 s | 3 s | opcional |

O atraso de entrega de um atalho ou de um worker pode ser de até o intervalo ocioso, além da carga da interface. O autosave mais espaçado implica maior janela de perda de edição não explicitamente salva em caso de crash. Salvamentos explícitos, troca de perfil e encerramento preservam o comportamento imediato. A leitura local continua opt-in; no modo Econômico não é desligada automaticamente ao selecionar o perfil, apenas pelo botão Modo leve ou por comando do usuário.

Escolha a paleta Wraeclast (original), Grafite (azul/cinza) ou Alto contraste. Fontes principais 9–13 e opção fixar a janela são persistidas. Os widgets ttk usam o tema nativo Clam; os campos de texto do painel usam a paleta escolhida. Alguns diálogos e gráficos auxiliares mantêm cores semânticas/fontes fixas. Nenhum efeito visual novo usa WebGL, renderer externo ou aceleração GPU obrigatória. Não muda ajustes do driver, resolução do jogo, plano de energia, swap ou serviços do sistema operacional.

## Alterações internas e garantias

- `deferred_ui.action`: callbacks de módulos fixos no código; módulos de geração, crafting, ranking e outros diálogos são importados sob demanda. Os 18 módulos principais ainda são construídos na inicialização. Primeira abertura de diálogo pode levar um pouco mais, em troca de menor carga inicial. Sem descarregar módulos arbitrariamente ou manipular `sys.modules`.
- `App.put`: não redesenha texto idêntico; reset de undo a cada substituição programática evita reter relatórios antigos e dados de perfis anteriores. Edições manuais conservam undo até 20 operações (não é um limite em bytes). O undo não recupera relatórios sobrescritos por ações programáticas.
- `ProfileWriter`: não relê nem reserializa perfil inalterado. Mantém snapshot estrutural independente para detectar mutação de listas/dicionários, compartilhando strings imutáveis. Mudanças são gravadas compactas, com fsync, substituição atômica e backup do estado anterior. O snapshot tem custo de RAM proporcional às estruturas mutáveis; não é um banco incremental. O guard stat (inode, tamanho, mtimes/ctime) recusa mudanças externas detectáveis, mas não substitui uma trava transacional para editores externos. Use backup e feche o overlay antes de editar. Na recuperação explícita o writer é reconstruído. Não apaga arquivos de usuário ou caches.
- `App.poll`: limita lote de entrega a 64 mensagens para evitar starvation do loop gráfico; agenda o próximo tick mesmo se um callback falhar. Cronômetro principal só agenda ticks quando iniciado. Compact overlay reduz refresh quando minimizado e atualiza ao mapear. HUD e log têm intervalos adaptativos. Windows: hotkey worker passa de espera de 30 ms para `MsgWaitForMultipleObjects` (QS_HOTKEY, timeout de 500 ms, sem novas dependências). Validação física Windows continua necessária.
- `datahub.Cache`: falha DNS ativa pausa compartilhada por hostname durante 120 s; outras URLs no mesmo host não repetem a resolução durante a janela. Cache antigo segue claramente identificado. Outros erros mantêm backoff por URL e Retry-After. **Rever DNS** limpa apenas pausas DNS na sessão; clique **Sincronizar agora** depois. Não altera DNS do sistema, TLS, proxy, credenciais ou restrições dos serviços. Não corrige o DNS indisponível do ambiente de desenvolvimento e não certifica os downloads de catálogos versionados. O importador offline continua disponível.

## Benchmark reproduzível

Na pasta `Wraeclast_Overlay`, em ambiente com Tk:

```sh
python -B benchmark_overlay.py --seconds 10
python -B benchmark_resource_stress.py --seconds 10
python -B benchmark_resource_stress.py --mode Econômico --seconds 10
```

Em Linux headless, prefixar com `xvfb-run -a`. Use o mesmo computador, resolução, versão Python, duração e ambiente, uma execução por vez. Cada processo usa perfil temporário, offline e hotkeys desativadas, sem alterar o perfil pessoal. O stress mede callback ocioso, CPU de um núcleo, RSS antes/depois de 48 relatórios sintéticos de 128.000 bytes, e 8 saves inalterados de aproximadamente 2 MiB de perfis sintéticos. Não mede FPS, GPU, consumo físico/vida útil do SSD, energia, temperatura, latência do jogo ou pico de catálogos/motores reais. Os números de RSS são amostras do processo, não total do sistema. Confira `Evidencias/TEST_REPORT_060.json`. O diagnóstico também informa consultas da fila e gravações evitadas nesta sessão.

Para comparação com o pacote anterior, executar a mesma fonte do benchmark a partir da pasta do código 0.59: `python -B -c "exec(open(r'/caminho/benchmark_resource_stress.py',encoding='utf-8').read())"` (ajuste o caminho). Não misturar módulos de versões diferentes. O coletor regular executa benchmark curto e smoke 060; o stress é opt-in. Não enviar arquivos de perfil ou console privado; revisão do retorno antes do envio.

## Próximas validações e arquitetura

1. Medir uso real de RAM, CPU, GPU, SSD e frametime com o jogo e com o overlay fechado/aberto, em Windows e Linux; testar hotkeys e recuperação de crash. Evitar prometer ganho de FPS com teste offline.
2. Reduzir picos de memória na leitura/validação de catálogos completos e cálculos de crafting; perfil de CPU de busca; armazenamento incremental e índices, com migração reversível e preservação de dados.
3. Retomar fontes de economia autorizadas, Essences, bancada, Omens e demais estados especiais, validar CLI reais e preços. Não afrouxar release gates. Manter roleta como entrada principal.

## Resultado observado nesta máquina

| Métrica | 0.59 | 0.60 Equilibrado | 0.60 Econômico |
|---|---:|---:|---:|
| RSS inicial (MiB) | 118.61 | 116.10 | 116.11 |
| CPU ociosa (% de um núcleo) | 0.5659 | 0.2124 | 0.1803 |
| Consultas da fila em 5 s | 50 | 20 | 10 |
| Aumento de RSS após 48 relatórios (MiB) | 11.97 | 0.86 | 0.86 |
| 8 saves inalterados (ms) | 46.9 | 0.8 | 0.4 |
| Leituras textuais de perfis em 8 saves | 8 | 0 | 0 |
| Tamanho JSON sintético (bytes) | 2101098 | 2099819 | 2099854 |

Uma rodada final por variante, Linux/Xvfb, offline e sem jogo. Resultados não representam garantias de ganho em outras máquinas. A diferença de tamanho do JSON depende do formato e dos dados; a v0.60 também contém preferências.
