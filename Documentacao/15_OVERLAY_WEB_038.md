# Overlay externo — 0.38-dev

O laboratório HTML passa a ter um host opcional em janela nativa sempre no topo. Não é injeção de DLL, hook gráfico, browser dentro do processo PoE ou controle de input. Use PoE 1/2 em modo janela sem bordas; fullscreen exclusivo pode impedir a sobreposição. Não há garantia de suporte pelo compositor nem certificação pela GGG. Não foi testado durante gameplay.

## Modos
- Painel/Companion → Overlay compacto: janela Tk existente no processo do Wraeclast. Sem dependências novas. Atualiza o resumo do PoB ativo quando a build, perfil ou nível muda, no máximo uma vez por segundo. Botões abrem roleta e módulos reais (Craft, Build, Leveling, Mercado, comparação por clipboard). O clique no botão de copiar item apenas lê o clipboard já preenchido manualmente. Fixar/desfixar e fechar via Esc. Ctrl+Shift+F6 é um atalho **local**, não global. Fechar a janela compacta não encerra o desktop.
- Painel/Companion → Overlay Web: host HTML opcional, janela redimensionável de 520x660, sempre no topo quando permitido pelo gerenciador de janelas. Abre as nove telas locais existentes. O resumo do PoB chega em memória, por stdin do processo filho (máx. 128 KiB); não há XML bruto, perfil completo ou nome do personagem. É uma fotografia na abertura; se o contexto mudar, o desktop encerra o host na próxima verificação (aprox. 1s). Reabra para atualizar. Não executa o solver Python nem importa automaticamente preços/PoB. A roleta completa continua no desktop; Build Lab HTML é experimental e independente.
- O HTML estático antigo permanece como modo de teste offline no navegador. Não hospedar perfis ou expor o backend sem um projeto de segurança separado.

## Iniciar
Windows: `INICIAR_OVERLAY_WEB.bat` ou `INICIAR.bat --overlay` (nativo). Linux: `sh INICIAR_OVERLAY_WEB.sh` ou `sh INICIAR_LINUX.sh --offline --overlay`. Não abra outra instância se o desktop já estiver rodando: use seus botões.

A opção HTML exige o pacote opcional `pywebview` no mesmo Python que executa o desktop. Instalação manual pelo desenvolvedor: `python -m pip install pywebview` em ambiente apropriado. Windows: Microsoft Edge WebView2 Runtime e dependências do pywebview. Linux: GTK3, PyGObject e WebKitGTK compatíveis com o Python da distribuição; não há instalação automática de pacotes do sistema. O host solicita explicitamente EdgeChromium/GTK, sem depender de fallback para renderizadores antigos. Se faltar o pacote ou o renderer falhar, o painel nativo abre como alternativa. Consulte https://pywebview.flowrl.com/guide/renderer e https://github.com/r0x0r/pywebview/blob/master/docs/api/README.md. Versão efetiva do pywebview e runtime ainda precisam ser registradas pelos testadores; não foram instalados neste ambiente.

## Segurança e limites
`overlay_web_host.py` usa HTML em memória, CSP que bloqueia conexões de rede, modo privado e sem servidor HTTP ou API Python exposta ao JS. Texto JSON é escapado antes da inclusão. O filho não lê arquivos de perfil; o desktop apenas envia resumo sanitizado. O host tem suas próprias calculadoras JS e não modifica o PoB ativo. O modo HTML tem barra de título normal e pode receber foco; não possui transparência click-through, captura de tela, tracking da janela do PoE ou atalhos globais novos. O processo filho é encerrado na troca de contexto/saída normal; um encerramento forçado do desktop pode exigir fechar a janela auxiliar manualmente. O CSP restringe o documento, não é sandbox do runtime de terceiros nem garante ausência de telemetria do sistema.

## Aceitação externa
Windows (WebView2) e Linux (GTK/X11/XWayland): testar abertura, janela sem bordas, Alt+Tab, redimensionamento, DPI, foco/atalhos, fechamento, troca de perfil, ausência de processos órfãos e RAM/CPU/FPS. Em Wayland, o compositor decide se on-top é respeitado. Confirmar que não atrapalha o input do jogo. Repetir com modo Tk e registrar diferenças. Não certificar fullscreen exclusivo ou anticheat sem validação. A versão 1.0 mantém sete gates abertos.

## Evidências locais
556 testes unitários (7 novos), 7 smokes Tk direcionados, backend HTTP simulado e smoke Chromium dos nove painéis e modo compacto. O host WebView foi testado por mock de contrato; sua janela real não foi executada, pois `webview`, GTK Python e Qt não estavam disponíveis. Não houve benchmark nesta rodada nem regressão de todos os smokes Tk. Veja `Evidencias/TEST_REPORT_038.json`.
