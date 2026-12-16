# Wraeclast Intelligence Suite — pacote consolidado para conclusão

**Código 0.73-dev | PoE 1 e PoE 2 | Windows/Linux | overlay externo nativo e HTML opcional.** Não é a versão 1.0 nem uma release candidate aprovada. Este é o pacote único mais recente; não é necessário instalar versões intermediárias.

**Linux:** [guia de entrega e publicação](Documentacao/40_LINUX_HANDOFF_063.md). Execute `sh Wraeclast_Overlay/INICIAR_LINUX.sh --check` e `sh Wraeclast_Overlay/INICIAR_LINUX.sh --teste` antes da coleta.

## Comece aqui — retorno para o proprietário

**Este pacote contém a v0.73-dev, incluindo [auditoria de catálogos e classes](Documentacao/50_CATALOG_AUDIT_073.md), [Anoint/Instill e empacotamento validado](Documentacao/49_ANOINT_RELEASE_072.md), [Gaming adaptativo e Client.txt sob demanda](Documentacao/48_ADAPTIVE_GAMING_071.md), [memória gráfica WDDM no Windows](Documentacao/47_WDDM_GPU_070.md), [GPU/VRAM sob demanda](Documentacao/46_GPU_MONITOR_069.md), [comparação antes/depois de frametime](Documentacao/45_PERFORMANCE_COMPARE_068.md), [janela segura e diagnóstico de visibilidade](Documentacao/44_WINDOW_SAFETY_067.md), correção de portabilidade do CSV e análise offline de frametime CSV (Diagnóstico → Frametime CSV), memo limitado de busca local, revalidação HTTP 304 por metadados, backup de perfis em blocos, preflight Linux, perfil temporário offline, validação de cache e monitor de recursos sob demanda, polling por tarefa, cache limitado do solver adaptativo, Gaming temporário, limite de workers pesados, gravação streaming do cache e hashes por registros, perfil de desempenho, paletas, importações sob demanda, autosave sem releitura quando inalterado, pausa DNS por host, seleção de bases/mods versionados e leitura de dados locais PoB PoE2 e normalização de requisitos de gemas RePoE PoE1, leitura assistida de requisitos de itens e composição integrada, com os recursos de dados e ranking anteriores, além do kit de coleta na raiz.** Não precisa instalar patches anteriores. O objetivo é conseguir reproduzir as falhas nas máquinas dos colaboradores e devolver evidências úteis ao próximo ciclo de desenvolvimento.

1. Extraia tudo em pasta nova. Instale Python 3.11+ com Tkinter e SQLite. Não execute como administrador/root. Abra o aplicativo offline conforme as instruções abaixo, preferencialmente com perfil temporário (guia 03).
2. Na raiz do ZIP extraído (ao lado deste LEIA-ME), execute **`GERAR_RETORNO_WINDOWS.bat`** no Windows ou **`sh GERAR_RETORNO_LINUX.sh`** no Linux. Feche o overlay antes. Isso executa a suíte, backend simulado, smokes, benchmark e diagnóstico; não abre o jogo nem habilita consultas externas por padrão.
3. Ao terminar, abra a pasta indicada em `~/Wraeclast_Retornos/Retorno_...` (no Windows, dentro de sua pasta de usuário). Revise `RETORNO_AUTOMATICO_REVISAR.zip` e preencha `PREENCHER_RETORNO.md` na mesma pasta. Envie **ambos** ao proprietário, mesmo se o código de saída for diferente de zero. O formulário dentro do ZIP é uma cópia em branco; envie a versão preenchida separadamente.
4. Instale/configure motores e fontes autorizadas conforme os guias 02, 03, 04, 05 e 18. Repita a coleta com `--engines` e, se autorizado, `--sync`. Faça os testes reais e registre passos, resultado esperado/observado e evidências sanitizadas. Para retornar código alterado, envie patch/commit privado ou somente arquivos de código revisados, com a identificação da base.

### Opções de coleta

Em terminal na raiz (Windows use `py -3 -B GERAR_RETORNO.py`; Linux use `python3 -B GERAR_RETORNO.py`):

```text
python3 -B GERAR_RETORNO.py --quick
python3 -B GERAR_RETORNO.py --engines --web
python3 -B GERAR_RETORNO.py --sync --include-catalogs
python3 -B GERAR_RETORNO.py --reproduce smoke_041_candidates_ui.py
```

`--quick` pula GUI e benchmark; não é validação integral. `--web` requer Playwright/Chromium instalados; `--engines` executa a consulta de CLI confiável detectada localmente, sem validar os cálculos. `--sync` consulta catálogos públicos, e `--include-catalogs` inclui os arquivos de catálogo disponíveis no ZIP de retorno; confirme permissão de compartilhamento antes. Para dados de mercado real, use o coletor original com os parâmetros do guia 03, somente após confirmar autorização. A opção `--reproduce` reexecuta um arquivo `test_*.py` ou `smoke_*.py` existente em perfil temporário e salva o console local, sem criar ZIP de envio.

O novo ZIP de retorno inclui identificação da base (hash do manifesto e lista de arquivos rastreados divergentes), resultados de testes/benchmark e diagnóstico, quando produzidos. Código de saída, relatórios ausentes e flags ficam registrados. O coletor não inclui logs brutos do aplicativo, perfis, clipboard, credenciais ou console privado no ZIP final. **Não envie `CONSOLE_PRIVADO_NAO_ENVIAR.txt`, `coleta.zip` nem a pasta de dados.** Se houver traceback relevante, copie apenas o trecho necessário, anonimize caminhos e dados, e anexe ao formulário. Não há upload automático.

### Divisão das primeiras tarefas

- Windows: instalação limpa, smoke, PoB/PoE2Brain, HUD e atalhos, filtro e benchmark durante jogo.
- Linux: instalação limpa, X11/XWayland, Steam/Proton, overlay, atalhos e benchmark durante jogo; Wayland puro continua pendente.
- Integrações: preços e ofertas autorizadas, catálogos reais por patch e resultados do motor; implementar o que falta no documento 18. Conferir as exigências do arquivo RELEASE_GATES.json antes de propor aprovação.

**Prioridade:** não redesenhar o layout nem recomeçar o projeto. Primeiro levantar evidências de funcionamento e falhas, depois corrigir código e adicionar regressões. Nenhum dos sete gates está aprovado.

## Para os desenvolvedores
O proprietário está temporariamente sem acesso ao computador. O objetivo é um assistente leve para escolher e evoluir builds, avaliar itens, planejar crafting e comparar custos, sem controlar gameplay. O código integral está em `Wraeclast_Overlay/`. Preserve o layout até aprovação, a roleta como porta de entrada e os sete requisitos do arquivo `RELEASE_GATES.json`. Não é preciso reconstruir o projeto.

**Comece por `Documentacao/22_ROADMAP_E_ESTOQUE_045.md`, `Documentacao/39_RESOURCE_MONITOR_062.md`, `Documentacao/38_RESOURCE_ARCHITECTURE_061.md`, `Documentacao/37_PERFORMANCE_060.md` e `Documentacao/18_HANDOFF_041.md`**: o documento distingue tarefas de programação ainda abertas de validações que dependem de dados, motores e plataformas reais. A matriz funcional (01) é o inventário completo de capacidades e limitações. O plano (02) contém os critérios de aceitação de cada gate; o guia (03) contém comandos e coleta de evidências. Não marque um gate como validado apenas porque uma fixture passou.

## Executar
Extraia todo o ZIP em pasta nova. Tenha Python 3.11+, Tkinter e SQLite (sem pacote pip obrigatório). Na pasta `Wraeclast_Overlay`:

- Windows: `INICIAR_OFFLINE.bat` para o núcleo local, `INICIAR.bat` para execução normal.
- Linux (X11/XWayland): `sh INICIAR_LINUX.sh --offline` ou `sh INICIAR_LINUX.sh`.
- Testes: `python -B -m unittest discover -q` (ou `python3`), esperados 883 testes.
- Diagnóstico compartilhável: `VALIDAR_E_EXPORTAR.bat` (Windows); `sh VALIDAR_LINUX.sh "$HOME/Wraeclast_Validacao" --engines` (Linux, pasta de saída nova). Confira o guia 03 antes de ativar rede ou motores. Não envie perfis/tokens/logs privados.
- Release gate: `python -B check_release_gates.py` **deve retornar 1** enquanto os sete requisitos estiverem abertos.

O atualizador é opcional para instalações conhecidas: leia `Atualizador/LEIA-ME.md`. Não sobrescreva uma instalação modificada manualmente.

## Jornada principal
Painel → **Já tenho minha build / Girar roleta**. Importe um PoB ou use a biblioteca da roleta; é possível importar XML/TXT em lote. Aceitar sorteio cria perfil independente e ativa a mesma build no Build Intelligence, Leveling e Craft por objetivo. Sem biblioteca, Ideias oferece conceitos experimentais, que não são builds completas nem validadas. O gerador de variantes usa conjuntos existentes. Em Build Intel → Variantes PoB → Combinar slots e gemas, escolha componentes individuais, gere até 12 combinações com referência original, estime o custo incremental dos equipamentos alterados pela coleta importada e compare pelo motor CLI local configurado. A referência não é duplicada na roleta. Templates de build permite até 11 receitas explícitas com componentes e árvores do mesmo PoB. Requisitos / recursos cria um checklist por candidato; importe requisitos por identidade exata do catálogo local versionado; os dados declarados da build ativa podem ser enviados ao Advisor por uma hora. Não inventa DPS/EHP. Na mesma janela Variantes PoB, gere suportes e expansões, depois use Compor build…; pode iniciar com o lote de itens gerados pelo Craft Solver. Selecione até um componente por dimensão. Avalie o lote CLI e use Interações CLI para comparar ganhos isolados e conjuntos. Consulte guia 32.

Build Intel → Craft por objetivo: selecione um slot, traduza os atributos suportados com catálogo/traduções e confirme metas. Busque bases e proponha candidatos a partir de anúncios importados com cabeçalhos avançados. Revise IDs e preços, selecione orçamento e custos recentes, planeje a política adaptativa e compare compra pronta. Use Buscar compra pronta e Aplicar menor anúncio para revisar candidatos pela meta; não é uma pesquisa ao vivo nem uma avaliação garantida. Depois de Planejar craft, use Conferir materiais no stash… para importar um JSON v1 autorizado e verificar cobertura e desembolso médio/máximo por tentativa, sem alterar o custo econômico. O mesmo painel calcula até dez reinícios usando estoque finito e reserva do pior ramo de desembolso antes de iniciar cada tentativa. O relatório também seleciona entre as políticas calculadas após falhas, com estoque restante e orçamento, sem executar ações. A lista de compras condicional mostra quantidades médias, máximas individuais, chance de precisar e desembolso por material/base. Se houver preço pronto, um cenário separado pode incluir compra após falha, assumindo disponibilidade e compatibilidade. O solver cobre apenas métodos e regras modelados; não é uma receita universal ou garantia de sucesso. Leveling → Equipamentos por estágio → Cesta do próximo estágio. Advisor reúne diagnósticos, custos conhecidos e lacunas. Não pressupõe inventário real.

No Painel/Companion → Overlay compacto: Price Check explícito do item copiado, build/leveling, crafting, mercado, recompensas, Advisor e mapas. O overlay externo não injeta código no jogo nem lê memória. Modo HTML opcional `pywebview` fornece resumo somente leitura e calculadoras; fallback nativo. Janela sem bordas recomendada, uso em gameplay ainda não certificado.

## Documentação (uma referência por assunto)
| Arquivo em `Documentacao/` | Uso |
|---|---|
| 01_MATRIZ_FUNCIONAL.md | Estado, limites, módulos de cada área |
| 02_PLANO_FINALIZACAO.md | Gates, critérios, responsáveis, fontes e arquitetura |
| 03_EXECUCAO_E_VALIDACAO.md | Instalação, testes e coleta de evidências |
| 04_CONTRATO_OFERTAS.md | JSON/HTTP de ofertas autorizadas |
| 05_CONTRATO_BUILDS.md | Feed de builds e variantes experimentais |
| 06_MODELO_RETORNO.md | Retorno dos testadores |
| 07_AUDITORIA_026.md | Auditoria histórica e dependências |
| 08_STASH_OFFLINE.md | Importação de inventário |
| 09_LEVELING_POB.md | Conjuntos e progressão |
| 10_SOLVER_ROLETA.md | Solvers e roleta |
| 11_BUILDER_REFERENCIAS.md | Reserva Mana/Spirit e sockets |
| 12_CRAFT_POR_OBJETIVO.md | Metas, bases, solver e métodos especiais |
| 13_INTEGRACAO_E_VALIDACAO_036.md | Integração CLI, bancada, CI e assistentes |
| 14_OTIMIZACAO_BUILD_037.md | Variantes de árvore e orçamento |
| 15_OVERLAY_WEB_038.md | Overlay externo e WebView |
| 16_OVERLAY_ITEM_039.md | Price Check e invalidação |
| 17_MECHANICS_MARKET_040.md | Recompensas, recursos e preços |
| 18_HANDOFF_041.md | Entrega anterior e trabalho final restante |
| 19_COMPRA_PRONTA_042.md | Compra pronta por metas |
| 20_CRAFT_INVENTARIO_043.md | Cobertura de materiais |
| 21_DESEMBOLSO_044.md | Desembolso por política, inventário e limites |
| 23_SELECAO_ESTRATEGIAS_046.md | Seleção entre políticas sob estoque e orçamento |
| 24_COMPRAS_CONDICIONAIS_047.md | Lista condicional de compras e cenário craft versus compra pronta |
| 25_BUILD_MIX_048.md | Variantes de componentes e custo incremental |
| 26_BUILD_TEMPLATES_049.md | Templates, requisitos declarados e recursos |
| 27_BUILD_UPGRADES_050.md | Comparação de déficits, metas de craft e requisitos de estágio |
| 28_BUILD_DATA_051.md | Catálogo de níveis, atributos CLI e ranking conjunto |
| 29_EXTERNAL_BLUEPRINTS_052.md | Componentes de PoB externo e projetos de afixos |
| 30_ITEM_GENERATION_053.md | Geração experimental de itens e avaliação em lote |
| 31_GEM_TREE_054.md | Seleção de suportes e expansão da árvore passiva |
| 32_COMPOSICAO_055.md | Composição e comparação de alterações isoladas e conjuntas |
| 33_TREE_SOURCE_056.md | Sincronização fixada e importação de export GGG |
| 34_GEM_SOURCE_057.md | Catálogo RePoE de requisitos e importação no lote |
| 35_POE2_GEM_SOURCE_058.md | Requisitos base de gemas ativas PoE2 por dados locais PoB |
| 36_EQUIPMENT_SOURCE_059.md | Par versionado RePoE, integração Data Hub e crafting |
| 37_PERFORMANCE_060.md | Arquitetura leve, preferências, benchmark comparativo, DNS e armazenamento |
| 38_RESOURCE_ARCHITECTURE_061.md | Gaming, controle de concorrência, cache streaming e benchmark de memória |
| 39_RESOURCE_MONITOR_062.md | Telemetria sob demanda, polling por worker, cache adaptativo e benchmark |
| 22_ROADMAP_E_ESTOQUE_045.md | Roadmap de conclusão e reinícios com estoque finito |

`Evidencias/TEST_REPORT_063.json` é a regressão desta entrega; relatórios anteriores são histórico. A pasta `.github/workflows/` prepara CI offline, ainda não executada em serviço externo. `Atualizador/` utiliza a pasta irmã como payload para evitar duplicação do código.

## Limites do pacote
Não basta instalar PoB/PoE2Brain para terminar o produto. A integração real de mercado, os catálogos e pesos reais, as regras especiais e os motores de build ainda precisam de evidências. O provedor estático de ofertas não obtém cotações novas. As regras de crafting e equivalência textual não estão certificadas por patch. O laboratório foi testado no Linux/Xvfb e Chromium, não com o jogo ou Windows real. A licença geral e a distribuição pública ainda exigem aprovação.

Para contribuir: use branch privada, faça alterações revisáveis e envie o formulário 06 preenchido, mais evidências sanitizadas. Nenhuma credencial ou dado pessoal é necessário no repositório. Sem automação de inputs, compras, crafts no jogo ou bypass. Não force os gates.
