# 16 | Consulta integrada no overlay — 0.39-dev

## Uso
Abra Overlay compacto em Painel ou Companion (ou `INICIAR.bat --overlay` / `sh INICIAR_LINUX.sh --overlay`). A aba Build / Leveling mostra o resumo salvo e, separadamente, métricas CLI reconhecidas do perfil/hash ativos, dentro de uma hora. A origem experimental continua explícita. Acesse Equip. por nível e Craft por objetivo diretamente no painel; ambos usam o PoB ativo e exigem suas confirmações habituais.

Na aba Preço / Item, copie o item manualmente no jogo e clique Ler item copiado. O painel consulta apenas a sessão de ofertas já importada ou recebida por provedor local, com a mesma regra de equivalência do Loot Inspector. Mediana só com cinco ou mais anúncios de texto equivalente; mostra fonte declarada, hora e faixa. Não confundir anúncios com vendas ou valor realizável. Item incompleto, amostra insuficiente ou sem coleta: preço desconhecido. Reavaliar usa o último texto lido, não o clipboard atual. Loot Inspector encaminha esse mesmo texto após confirmação se substituir um rascunho. Nenhum texto é gravado pelo painel, nenhuma ação é enviada ao jogo.

Ctrl+Shift+F10 local e o atalho Windows já existente Ctrl+Alt+F10 encaminham a leitura ao painel compacto quando está aberto e normal; senão, mantêm o comparador antigo. Não foi registrada nova hotkey global; Linux permanece com atalhos locais. Atalho Windows real ainda exige teste.

## Validade e consumo
O painel guarda apenas um item por janela. Troca de perfil limpa a consulta; alterações na sessão de ofertas invalidam conservadoramente a referência (inclusive mudanças em outras coletas). O preço expira após 15 minutos no PoE1 ou uma hora no PoE2, medidos desde a coleta; o timer de 1 s só confere contexto, revisão da sessão e validade, sem consultar a rede, reler clipboard ou recalcular a mediana. Reavaliar explícito refaz a consulta local. As métricas CLI são exibidas apenas se correspondem ao perfil e hash atuais e não estão vencidas, sem combinar números de métricas salvas e recalculadas. A sessão não comprova precisão dos motores.

## Limites e aceitação
O HTML/WebView continua com resumo somente leitura e sem RPC; novas ações ficam no painel Tk. O coletor de ofertas real, o cálculo real pelo PoB, o suporte de compositor, os atalhos globais Linux, o desempenho com jogo ativo e a certificação de mercado seguem pendentes. Não há DLL injection, hook gráfico, leitura de memória ou automação de inputs. Testar com janela sem bordas em ambos SOs, com preço recente, perda de coleta, troca de perfil, clipboard vazio e hotkey real. Verificar que o overlay não captura foco involuntariamente e medir FPS/frametime com e sem janela.

## Evidência
566 unitários; 8 smokes Tk direcionados; HTTP local simulado; HTML Chromium; benchmark Linux offline sem jogo (aprox. 114,3 MiB RSS, 1,00% de um núcleo, 0,31 s de inicialização). O benchmark mede desktop base, não mede jogo nem WebView. Ver `Evidencias/TEST_REPORT_039.json`. Bateria Tk integral não reexecutada; sem teste em Windows, mercado real ou WebView real.
