# 03 | Execução, validação e diagnóstico

## 1. Instalação limpa e teste isolado
Extraia o ZIP em pasta nova. Não sobrescreva instalação existente. Python 3.11+ com Tkinter/SQLite, sem pip obrigatório no núcleo. Verifique `python -m tkinter` (Windows) ou `python3 -m tkinter` (Linux). Use canal oficial do SO/distribuição; em Debian/Ubuntu Tk costuma ser `python3-tk`, em Fedora `python3-tkinter`. Não execute o overlay como admin/root. Feche outras instâncias. No Linux é necessário X11 ou XWayland com `DISPLAY`; Wayland puro não é suportado pelo launcher.

Windows PowerShell, dentro de `Wraeclast_Overlay`:
```powershell
$env:WRAECLAST_DATA_DIR = Join-Path $env:TEMP ('Wraeclast_Test_' + [guid]::NewGuid())
python -B -m unittest discover -q
.\INICIAR_OFFLINE.bat
```
Linux, dentro de `Wraeclast_Overlay`:
```sh
export WRAECLAST_DATA_DIR="$(mktemp -d)/WraeclastOverlay"
python3 -B -m unittest discover -q
sh INICIAR_LINUX.sh --offline
```
Esperado: 682 testes e 18 abas. Selecione jogo/liga/personagem e clique **Aplicar perfil**. Confira interface, seleção de jogo, clipboard manual e persistência. A versão normal abre por `INICIAR.bat` ou `sh INICIAR_LINUX.sh`. Offline desabilita sincronização; não isola perfis sem a variável de ambiente acima.

## 2. Dados e atualização
Windows: `%LOCALAPPDATA%\WraeclastOverlay`. Linux: `~/WraeclastOverlay` se existir; caso contrário `$XDG_DATA_HOME/WraeclastOverlay` ou `~/.local/share/WraeclastOverlay`. `LOCALAPPDATA` explícito preserva comportamento legado. `WRAECLAST_DATA_DIR` absoluto tem prioridade. Não há migração automática nem sincronização de perfis entre SOs. Antes de atualização, feche aplicativo, copie pasta de código e dados e mantenha backup local. Para atualizar uma base conhecida, siga `Atualizador/LEIA-ME.md`; para instalação limpa, não use atualizador. Recuperação de perfil na aba Diagnóstico exige confirmação; preserve arquivo original se houver corrupção. Não compartilhe a pasta de dados.

## 3. Coleta para enviar ao proprietário
O novo procedimento recomendado está na raiz: `GERAR_RETORNO_WINDOWS.bat` ou `sh GERAR_RETORNO_LINUX.sh`. Ele usa o coletor original, registra a identificação da base e gera ZIP de retorno e formulário. As instruções a seguir são para diagnóstico avançado ou coleta de mercado autorizada.
Após teste isolado, feche programa e remova **apenas** a variável temporária, se criada: `Remove-Item Env:WRAECLAST_DATA_DIR` no PowerShell, ou `unset WRAECLAST_DATA_DIR` no Linux. Para investigar catálogos reais já em cache, use o ambiente normal; a coleta não inclui perfis. Use pastas de saída novas em cada execução.

Windows:
```powershell
python -B coletar_validacao.py --out "$env:USERPROFILE\Downloads\Wraeclast_Windows_01" --engines
```
Linux:
```sh
sh VALIDAR_LINUX.sh "$HOME/Wraeclast_Linux_01" --engines
```
Também disponível `VALIDAR_E_EXPORTAR.bat`. O runner executa testes isolados, backend fixture, 38 smokes e benchmark, depois diagnóstico do cache público. `--no-gui` permite coleta sem display; registre os smokes não executados. `--engines` consulta CLI local confiável, não comprova cálculos. `--sync` é opt-in para catálogos públicos. Para mercado autorizado, adicione `--market-backend http://127.0.0.1:8766 --league-poe2 "NOME REAL" --sync-market --export-market` (para PoE1 use `--league-poe1`). Consulte `python coletar_validacao.py --help`. Não forneça credenciais em URL/argumentos compartilhados. Não desative TLS. Não provoque 429.

O ZIP de retorno pode incluir `diagnostico.json`, `testes_e_desempenho.json`, catálogos públicos PoE1/2 e preços normalizados quando disponíveis. Revise antes de enviar. Falha de rede, categoria ausente ou motor não instalado deve ser relatada, não ocultada. Execute isoladamente o teste que falhar para obter traceback; compartilhe versão anonimizada. A flag `--web` acrescenta teste opcional do navegador (Playwright e Chromium; pode definir `WRAECLAST_CHROMIUM` para executável confiável). O coletor não exporta logs brutos, perfis ou tokens. Catálogos e cotações precisam ter licença/permissão de compartilhamento.

## 4. Validação real por função
Use a sequência e evidências exigidas em 02. Complementos operacionais:
- Mercado: confirme autorização e contrato da fonte antes de ligar `INICIAR_BACKEND_TESTE.bat` ou `sh INICIAR_BACKEND_LINUX.sh`. Informe contato real quando solicitado; mantenha loopback e configure URL no Data Hub. Porta 8766 padrão. A ponte de ofertas (porta 8767) é outro serviço, a implementar. Não exponha à internet.
- PoB: instale motor confiável conforme sua documentação, sem automação de instalação neste projeto. PoE2Brain pode ser encontrado em `.venv/Scripts/poe2.exe`, `.venv/bin/poe2`, PATH ou fallback `uv run --no-sync poe2` quando configurado. PoE1 usa `pob` no PATH. Importe XML público na aba Itens / PoB, configure o motor em Integrações; teste status, DPS/EHP, item candidato, gemas e auditoria conforme flags suportadas. Use **Exportar diagnóstico CLI**. Compare com PoB GUI no mesmo cenário. Não execute binários Windows via Wine automaticamente; processos auxiliares do motor podem exigir encerramento próprio.
- Client.txt: aba Leveling, **Detectar Steam/Proton**, selecione log correto e reative leitura explicitamente. Busca locais convencionais Steam/Flatpak e bibliotecas VDF; seleção manual disponível. Não lê memória. Teste PoE1 e PoE2 separados.
- HUD: jogo em janela sem bordas (fullscreen exclusivo não suportado), fixação e modo compacto em Companion. Atalhos locais Ctrl+Shift+F7 menu radial, F8 Smart QoL, F9 ocultar/minimizar, F10 clipboard, F11 campanha, F12 craft. Globais Windows Ctrl+Alt+F7–F12, sujeitos a registro; globais Linux não implementados. Teste escala DPI, monitor e compositor; não force captura de inputs do jogo.
- Performance: registre RAM, CPU, FPS/frametime e latência com e sem overlay, mesma cena/configuração e duração comparável, jogo/patch/renderer/resolução/hardware identificados. Teste modo leve, rede indisponível, cancelamento, recuperação e fechamento. Linux: anotar distro, Steam nativo/Flatpak, Proton, X11/Wayland/XWayland separadamente. Validação de Linux real não substitui Windows.
- Filtros: verificar sintaxe, limites de regex e carregamento no cliente; não substituir filtro real sem backup. Testar dados ausentes e casos de equipamento incompatível.

## 5. Web preservada (opcional)
Abra `Wraeclast_Web.html` em navegador compatível. Caso o visualizador do celular bloqueie JS, em PC na mesma rede confiável execute `python servir_web.py --lan` e abra `http://IP_LOCAL_DO_PC:8765/` no celular. Sem `--lan`, loopback apenas. Não encaminhe portas no roteador; Ctrl+C encerra. Servidor entrega somente o HTML, não perfis/APIs. Cálculos web reduzidos, sem live market, integração desktop ou hospedagem fornecida. Teste opcional `smoke_web_022.py` exige Playwright/Chromium; não é dependência do desktop. `Roulette.html` legado é independente do overlay.

## 6. Referência de validação anterior
O relatório original `Evidencias/TEST_REPORT_024.json` registra 360 testes, 18 smokes em lotes, backend HTTP fixture e benchmark isolado Linux/Xvfb: ~113,1 MiB RSS, 0,265 s inicialização, 1,1311% de um núcleo lógico em ~5 s de amostra, 18 abas. Uma execução conjunta excedeu limite; um smoke precisou de ambiente isolado e passou. Não mede gameplay, Windows, motor ou mercado real. Os resultados atuais estão em `Evidencias/TEST_REPORT_041.json` e `Evidencias/VERIFICACAO_PACOTE.md`. Use o modelo 06 para encaminhar o resultado atual de cada testador.

## Teste da roleta integrada (v0.26)
Use Importar vários PoBs na roleta para carregar pelo menos dois arquivos XML/TXT do mesmo jogo e liga, abra a roleta pelo Painel/Itens/Build Intel, gire e aceite. Verifique perfil novo, hash do PoB, equipamentos e gemas, estágios de leveling e referência do Advisor. Confira que o perfil anterior foi preservado. Sem biblioteca, selecione Ideias; não pode ativar sem importar PoB compatível com classe e ascendência. Com teto Divine, itens sem custo manual válido não são elegíveis. Verifique também cancelamento de troca e reinício do app. O smoke `smoke_025_roulette_ui.py` cobre ativação, lote, deduplicação, persistência, configuração do motor e cancelamento com fixtures. Consulte 07 para a auditoria atual.

## Stash Analyzer (v0.27)
Veja 08 para formato, exemplo e teste local. O novo smoke verifica transferência ao Loot Inspector.
