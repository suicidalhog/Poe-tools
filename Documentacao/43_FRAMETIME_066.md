# Frametime Intelligence 0.66-dev — Windows/Linux

Menu **Diagnóstico → Frametime CSV**. Escolha um CSV encerrado. A análise usa um worker pesado compartilhado, cancelamento cooperativo e nenhuma consulta de fila quando o diálogo está ocioso. Não inicia PresentMon, não injeta código no jogo, não acessa memória do jogo e não persiste o CSV.

## Contratos

- PresentMon: `Application,ProcessID,SwapChainAddress,MsBetweenPresents` ou `MsBetweenDisplayChange`. Cabeçalhos case-insensitive, UTF-8 com BOM opcional, CSV separado por vírgula. A métrica é escolhida explicitamente, não misturada. Cada processo e swapchain é reportado separadamente; o filtro por executável é opcional. Não infere qual swapchain é o principal. Referência: https://github.com/GameTechDev/PresentMon/blob/main/README-ConsoleApplication.md e https://github.com/GameTechDev/PresentMon/blob/main/README-CaptureApplication.md.
- CSV genérico de qualquer SO: coluna `frametime_ms`, uma sequência independente, um intervalo por frame. Não confundir com logs de FPS/frametime amostrados a cada segundo, inclusive MangoHud em modo periódico. Não há conversor MangoHud automático.
- Limites: 32 MiB, 500 mil linhas, 16 fluxos, 64 KiB por linha, 128 colunas. Registros irregulares, arquivo alterado durante a leitura e cabeçalho incompatível são recusados. Valores ausentes, não finitos, abaixo de 0,000001 ms ou acima de 600000 ms são contados como inválidos; nunca substituídos por zero. CSV completo não é retido na memória; intervalos numéricos são guardados em arrays compactos e ordenados por fluxo para percentis exatos.

## Interpretação

FPS por intervalos = 1000 / média em ms. P50/P95/P99 por nearest-rank; 1% low = inverso da média dos ceil(n/100) intervalos mais lentos. Orçamento = 1000/FPS alvo; contabiliza intervalos estritamente acima do orçamento e de 2x. Amostras pequenas são sinalizadas. FPS por intervalo de apresentação pode diferir do FPS exibido, sobretudo em caso de frames descartados ou gerados. Não mede GPU/VRAM, nem determina a causa de stutter.

## CLI e benchmark

```sh
cd Wraeclast_Overlay
python -B frametime.py captura.csv --metric present --target 30 --application PathOfExileSteam.exe
python -B frametime.py captura.csv --metric display --target 60 --json
python -B frametime.py intervalos.csv --metric generic --target 30
python -B benchmark_frametime.py
python -B -m unittest test_frametime -v
```

O benchmark usa 100 mil intervalos sintéticos. Não é uma captura real de PoE, não indica ganho de FPS. Validação física, formatos completos de outras ferramentas e comparação de capturas continuam pendentes. Não envie CSVs sem revisar nomes de processos e dados privados. O kit de retorno não coleta capturas automaticamente.
