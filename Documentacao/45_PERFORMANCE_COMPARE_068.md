# Performance Advisor 0.68-dev

Diagnóstico → Frametime CSV → Comparar 2 CSVs. Selecione métrica e FPS alvo, depois a captura ANTES e DEPOIS. PresentMon: mesmo executável, um fluxo por captura (exporte separadamente); PID e swapchain podem mudar entre sessões. CSV genérico: coluna `frametime_ms`, uma linha por intervalo de frame. Não use amostras periódicas de FPS. Use capturas encerradas, distintas, da mesma cena/carga/resolução/duração, alterando apenas a variável em teste.

Variações relativas de FPS por intervalos, P50/P95/P99 e 1% low; proporções de intervalos acima do orçamento em pontos percentuais. FPS maior e frametime menor tendem a indicar melhores resultados comparáveis, mas diferenças observadas não provam causalidade nem FPS exibido. Avisos para menos de 100 intervalos válidos, contagens com razão superior a 2 e intervalos inválidos. Cada CSV limitado a 32 MiB, 500 mil linhas, 16 fluxos no parser; comparador exige apenas um fluxo válido. Processamento sequencial, worker compartilhado cancelável, nenhum processo de captura, telemetria contínua ou gravação automática. Não mede GPU/VRAM. Compare condições fisicamente equivalentes.

Exemplo sintético: 100 intervalos de 20 ms contra 100 de 10 ms, alvo 60 FPS: 50 → 100 FPS por intervalos (+100%); P99 20 → 10 ms (-50%); acima do orçamento 100% → 0% (-100 p.p.). Não representa gameplay.

Validação: 8 novos testes e extensão do smoke 066. Correções 067 preservadas. O modo seguro Linux continua disponível com `sh INICIAR_LINUX.sh --offline --safe-window --overlay`; caminho do log: `sh INICIAR_LINUX.sh --logs`. Não é confirmação de correção do KDE/Wayland físico.
