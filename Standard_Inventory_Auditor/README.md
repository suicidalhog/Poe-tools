# PoE Standard Inventory Auditor — MVP

Ferramenta local e offline-first para catalogar screenshots de stash e textos de itens do Path of Exile 1 Standard.

## O que esta versão faz

- Importa imagens em lote: PNG, JPG/JPEG, WEBP, BMP e TIFF.
- Calcula SHA-256 para identificar arquivos repetidos (duplicata **exata**).
- Calcula um hash perceptual leve ("average hash") por imagem e sinaliza candidatos a duplicata **visual** (quase idêntica, mas não byte a byte) para revisão manual — nunca remove ou mescla registros sozinho. Veja "Limitações importantes" abaixo: é um heurístico grosseiro, não um reconhecedor de itens.
- **Possíveis duplicatas de item entre registros diferentes** (botão "Possíveis duplicatas de item"): agrupa Únicos e Raros com o mesmo nome/base/nível de item vistos em mais de um registro — útil para quando o mesmo item físico acaba sendo fotografado ou importado mais de uma vez em lotes diferentes. Ver "Possíveis duplicatas de item" abaixo para o escopo exato e por que Normal/Mágico/Moeda/Gema/Carta de divinação/Mapa nunca entram nessa checagem.
- Registra imagens e textos em SQLite local, com a importação rodando em segundo plano (thread separada) para não travar a interface em lotes grandes.
- Marca cada registro com a aba de origem (`source_tab`): ao importar uma pasta, o nome da pasta vira a aba — o fluxo recomendado é uma pasta por aba de stash (ex.: `Tab01_Uniques/`, `Tab02_Currency/`).
- Importa arquivos TXT com texto de item copiado do jogo (Ctrl+C).
- Extrai campos preliminares (raridade, nome, base) reconhecendo os layouts de Normal, Magic, Rare, Unique, Gem, Currency, Divination Card e Quest Item — cada rarity tem uma estrutura diferente no texto colado pelo jogo, e a versão anterior só tratava corretamente o layout de Unique.
- OCR opcional usando Tesseract + Pillow + pytesseract, com **confiança real** lida da própria saída do Tesseract (`image_to_data`), não estimada — um resultado com baixa confiança fica marcado como tal (`ocr_confidence`: `high`/`medium`/`low`/`empty`) em vez de ser tratado como leitura confiável. Texto e confiança vêm da mesma passada do Tesseract (não roda o reconhecimento duas vezes por imagem). Opcionalmente, uma região de recorte (botão "Região de OCR") pode ser salva e aplicada antes do OCR rodar em cada imagem — ver "Região de OCR (recorte do tooltip)" abaixo.
- Catálogo opcional de nomes de únicos (`known_unique_match`): se você fornecer um JSON próprio (ver "Catálogo de únicos" abaixo), o nome extraído é comparado contra ele — só confirma a correspondência quando a raridade extraída é Unique e, se o catálogo tiver registrado uma base para aquele nome, a base extraída bate com ela. Sem esse arquivo, o campo nunca é preenchido — o projeto não inclui nenhuma lista de itens pré-carregada.
- **Itens legacy, a partir de um catálogo que você mesmo verifica** (botão "Catálogo de itens legacy (opcional)"): compara um trecho de texto que você já confirmou ser exclusivo da variante legacy de um único contra o texto bruto do item importado, e sinaliza a correspondência na coluna "Possível legacy" — só uma pista, nunca um veredito. O `legacy_status` do registro só muda quando você mesmo confirma, selecionando a linha e clicando em "Marcar selecionados: legacy"/"Marcar selecionados: atual". Ver "Itens legacy" abaixo para o porquê de não haver uma fonte de dados histórica automatizada.
- **Reconhecimento visual de ícones, a partir de um catálogo que você mesmo constrói** (botão "Reconhecimento visual de ícones"): divide uma screenshot já importada em células de grade (12x12, 24x24 ou um tamanho personalizado), calcula um hash perceptual por célula e compara contra um catálogo local de ícones que você rotula manualmente, ícone por ícone, na própria interface. A screenshot pode já vir recortada rente à grade, ou a janela do jogo inteira: um botão "Detectar painel automaticamente" localiza o painel sozinho, medindo a periodicidade real das linhas da grade nos pixels (nunca um palpite) e sempre mostrando uma prévia para confirmação antes de usar. Uma vez rotulado, qualquer outro ícone (nesta ou em screenshots futuras) que hashear perto o suficiente é reconhecido automaticamente, sem precisar copiar o texto do item. Nenhuma imagem de ícone de terceiros é baixada, incluída ou redistribuída por este projeto — ver "Reconhecimento visual de ícones" abaixo para limitações.
- **Categorização automática (`category`)**: todo item importado via texto recebe uma categoria descritiva — `currency`, `fragment`, `divination_card`, `map`, `gem`, `quest_item`, `unique_known`/`unique_unknown`, `rare`, `magic`, `normal` ou `uncategorized` — derivada apenas da raridade, da `Item Class` do próprio texto colado e (para únicos) do catálogo opcional de únicos. Nunca é um julgamento de valor, só uma etiqueta descritiva.
- **Sugestão de preço via poe.ninja** (botão "Consultar preço (poe.ninja)"): consulta a API pública e somente leitura do poe.ninja (sem login, sem credenciais de conta) para os itens selecionados na tabela, na liga informada no campo "Liga" (padrão `Standard`). Ver "Categorização e sugestão de preço" abaixo para o que é suportado, o que não é, e por que o resultado nunca é uma garantia de venda.
- **Sugestão de craft sobre a base do item** (botão "Sugestão de craft (RePoE)"): para um item selecionado, lista os prefixos/sufixos tecnicamente possíveis na base dele, consultando ao vivo os dados públicos do projeto [RePoE](https://github.com/brather1ng/RePoE) (minerados do próprio jogo, nunca incluídos neste repositório). Ver "Sugestão de craft" abaixo para o que é modelado, o que não é, e por que nunca é uma garantia.
- **Conversor de moeda (referência)** (botão "Conversor de moeda (poe.ninja)"): converte uma quantidade de uma moeda/fragmento para outra usando o `chaosEquivalent` do poe.ninja como preço médio de referência. Não é uma ferramenta de flip/arbitragem — ver "Conversor de moeda" abaixo para o porquê.
- **Sincronização via API oficial da GGG (opcional, botão "Conectar conta PoE (API oficial)")**: importa automaticamente todos os itens do stash e dos personagens de uma liga, via login OAuth2 oficial (não usa POESESSID nem senha) — ver "Sincronização via API oficial da GGG" abaixo para escopo, limitações e por que isso é totalmente opt-in.
- Exporta o inventário catalogado para CSV, com todas as colunas acima.
- Mantém os arquivos originais intactos; não acessa memória do jogo, não automatiza gameplay.

## Limitações importantes

Esta é uma base de catalogação, não um detector confiável de itens legacy nem um reconhecedor visual de itens. Em particular:

- **O reconhecimento visual de ícones depende inteiramente do que você mesmo rotular.** Não há (e não haverá) uma biblioteca de ícones de referência baixada de terceiros — ver a seção "Reconhecimento visual de ícones" abaixo para como o catálogo é construído e suas limitações reais (recorte da screenshot, zoom/escala da UI, threshold de correspondência).
- **A duplicata visual é um heurístico grosseiro.** O hash perceptual compara a imagem inteira (incluindo o fundo escuro do inventário), então duas screenshots de abas diferentes podem ser sinalizadas como "parecidas" mesmo sendo abas distintas. Trate o sinal como "vale a pena olhar de novo", nunca como confirmação.
- **OCR de uma screenshot de aba inteira tende a não recuperar mods/tooltips** que não estejam visíveis na imagem (o tooltip do item só aparece com o mouse em cima dele). A confiança reportada ajuda a distinguir uma leitura provavelmente boa de uma provavelmente ruim, mas não substitui conferência manual.
- **Nenhum item deve ser classificado como legacy sem inspeção dos mods e comparação com fontes históricas verificáveis.** A coluna `legacy_status` existe apenas como espaço reservado no banco para uma fase futura e hoje é sempre `"not_evaluated"` — não há (e não deve haver) uma base de mods históricos inventada aqui.
- **Sem cruzamento com builds** (Magic Find, bosses, conteúdo geral). Isso precisa de uma definição de build (slots, mods desejados, prioridades) que ainda não existe no projeto; ver "Próximas etapas".
- **O preço sugerido nunca é garantia de venda.** É um retrato do que o poe.ninja viu listado recentemente na liga escolhida, sujeito a atraso de cache (até ~20 minutos neste app, e o próprio poe.ninja atualiza a cada ~15 minutos), listagens desatualizadas/não vendidas e variação normal de mercado. Trate como ponto de partida para negociar, não como preço fechado.
- **Cobertura de preço incompleta, de propósito.** Raros não são precificados pelo poe.ninja (não há catálogo de raros lá) e por isso nunca recebem sugestão de preço aqui. Cartas de divinação, óleos, fósseis, essências, scarabs, omens e tattoos são precificados via o endpoint de câmbio do poe.ninja (`exchange/current/overview`); relíquias e tinctures (só raridade Única) via o endpoint de estoque — ver "Categorização e sugestão de preço" abaixo. Cluster jewels continuam deliberadamente sem suporte: o poe.ninja as identifica pelo notable/contagem de passivas, não pelo nome aleatório do item, o que a busca por nome deste projeto não consegue casar — ver a explicação completa na seção abaixo. Qualquer combinação não mapeada retorna `"tipo_nao_mapeado"`, nunca um preço inventado.
- **A lista de afixos abertos da sugestão de craft nunca é uma probabilidade real, nem uma garantia.** Ela só diz "este afixo tem peso de spawn maior que zero nesta base hoje" — não modela o peso relativo entre afixos concorrentes nem restrições específicas da liga. Já as abas de essências e bancada de crafting **são** garantias (pelo custo mostrado), e a aba de fósseis mostra efeitos garantidos mais uma indicação qualitativa (nunca um peso recalculado). Ver "Sugestão de craft" abaixo para o escopo exato de cada aba.

Por padrão (todos os recursos acima), a aplicação não se conecta à conta GGG e não solicita POESESSID, senha ou tokens. A sincronização via API oficial descrita abaixo é a única exceção, e é **opt-in**: requer que você mesmo registre um app na GGG (ou já tenha um registrado) e clique explicitamente em "Conectar conta PoE"; nada é lido da sua conta até você fazer isso.

## Requisitos

- Python 3.10 ou superior.
- Tkinter (normalmente incluído na instalação do Python).
- Para OCR e para o hash perceptual de duplicata visual:

```bash
python -m pip install -r requirements-ocr.txt
```

No Windows, instale o Tesseract separadamente e, se necessário, configure o executável no PATH. Sem essas dependências, a importação de imagens continua funcionando (sem OCR e sem hash perceptual), e a importação de TXT não é afetada.

## Executar

### Windows

Dê duplo clique em `run_windows.bat` ou execute:

```powershell
py app.py
```

### Linux

```bash
chmod +x run_linux.sh
./run_linux.sh
```

## Fluxo recomendado

1. Para cada aba do stash, copie as screenshots dessa aba para sua própria pasta (ex.: `Tab01_Uniques/`, `Tab02_MF_Gear/`). O nome da pasta vira a aba de origem no banco e no CSV.
2. Use "Importar pasta (= 1 aba)" para cada pasta, uma de cada vez.
3. Importe os textos de itens copiados do jogo (Ctrl+C) em arquivos `.txt` — individualmente ou numa pasta, do mesmo jeito.
4. (Opcional) Carregue um catálogo de únicos próprio pelo botão "Catálogo de únicos (opcional)" antes de importar, se quiser o campo `known_unique_match` preenchido.
5. (Opcional) Abra "Reconhecimento visual de ícones", selecione uma das screenshots já importadas, escolha o layout da grade e clique em "Detectar". Rotule alguns ícones — com o tempo, à medida que você rotula os itens que mais se repetem, cada vez mais ícones são reconhecidos automaticamente em screenshots futuras sem precisar copiar o texto do item.
6. (Opcional, requer internet) Selecione uma ou mais linhas na tabela e clique em "Consultar preço (poe.ninja)" para preencher a coluna de preço estimado. Ajuste o campo "Liga" se não estiver jogando em Standard.
7. (Opcional, requer internet) Selecione uma única linha com base extraída e clique em "Sugestão de craft (RePoE)" para ver os prefixos/sufixos possíveis nessa base. A primeira consulta baixa ~17 MB de dados de referência do RePoE; buscas seguintes usam o cache local por até 24h.
8. (Opcional, requer internet) Abra "Conversor de moeda (poe.ninja)" para converter quantidades entre moedas/fragmentos pelo preço médio de mercado.
9. Exporte o CSV para revisão e classificação posterior. Revise especialmente as linhas com `ocr_confidence` baixo e as marcadas como possível duplicata visual.
10. Preserve os originais. O banco SQLite fica na pasta de dados do usuário, não junto às screenshots.

## Catálogo de únicos (opcional)

Formato esperado — um JSON simples `{"nome do item": "base ou null"}`, por exemplo:

```json
{
  "Headhunter": "Leather Belt",
  "Mageblood": "Heavy Belt"
}
```

Este projeto **não fornece** esse arquivo nem nenhuma lista de itens: a comparação só acontece se você mesmo criar e carregar um catálogo verificado (por exemplo, a partir do wiki oficial). Sem o arquivo, `known_unique_match` nunca é preenchido — nada é adivinhado.

## Itens legacy (catálogo fornecido pelo usuário, opcional)

O roadmap original pedia um catálogo de mods/itens legacy com evidência histórica. Isso foi investigado a fundo (ver também o roadmap item 4 abaixo) e a conclusão foi: **não existe uma fonte de dados automatizável e verificável acessível a partir daqui.** A poewiki (`poewiki.net`) tem exatamente o dado estruturado necessário — uma seção "Legacy variants" por item único, comparando linha a linha a versão atual com cada variante descontinuada — mas bloqueia acesso automatizado (tanto a página renderizada quanto o próprio endpoint de API `action=cargoquery`) com proteção anti-bot. A alternativa acessível (poedb.tw, mesma licença) só tem histórico em texto corrido por página, não uma tabela limpa de valor-antigo-vs-atual, e o RePoE (a fonte que este projeto já usa e confia para craft) nunca publicou dado de item único nenhum — só nomes e arquivos de arte (`uniques.json`). Ou seja: a fonte certa está bloqueada, e nenhuma alternativa acessível é confiável o bastante pra este projeto tratar como verdade sem checar.

Por isso a solução aqui é a mesma já usada pro catálogo de únicos acima: **você mesmo mantém um arquivo JSON verificado**, carregado via o botão "Catálogo de itens legacy (opcional)". Formato:

```json
{
  "Nome do Único": [
    {"pattern": "texto da linha de mod que você já confirmou ser só da variante legacy", "note": "como você confirmou isso"}
  ]
}
```

Cada `pattern` é comparado como um trecho de texto literal (sem diferenciar maiúsculas/minúsculas) contra o texto bruto do item já importado. Isso é deliberadamente mais simples que uma comparação de faixa numérica: o projeto não tem como verificar sozinho qual é a faixa *atual* de um único específico (a mesma limitação do RePoE citada acima), então o valor que distingue a variante legacy também precisa vir de você, já conferido.

Quando um padrão bate, a coluna "Possível legacy" da tabela principal mostra qual padrão casou — **isso é só uma pista para revisão, nunca um veredito**: o `legacy_status` do registro continua `"Não avaliado"` até você mesmo confirmar, selecionando a(s) linha(s) na tabela e clicando em "Marcar selecionados: legacy" ou "Marcar selecionados: atual". Sem catálogo carregado, a coluna de pista fica sempre vazia e nada muda no fluxo existente.

## Reconhecimento visual de ícones

Como funciona, em termos simples:

1. Você importa uma screenshot de uma aba do stash (como já fazia). Pode ser já recortada rente à grade, ou a janela do jogo inteira — ver "Detecção automática do painel" abaixo.
2. No botão "Reconhecimento visual de ícones", seleciona essa screenshot, escolhe o layout (stash normal 12x12, quad 24x24, ou personalizado) e clica em "Detectar". A ferramenta divide a imagem em células e calcula um hash perceptual por célula.
3. Ícones que ainda não batem com nada no catálogo aparecem na lista "ainda não catalogados". Clique em um, veja o recorte ampliado, digite o nome/base/raridade e clique em "Salvar no catálogo".
4. A partir daí, qualquer célula (na mesma screenshot ou em futuras) cujo hash fique perto o suficiente do hash salvo é reconhecida automaticamente — sem precisar copiar o texto do item no jogo.

**O que isso não é:** não é um classificador que "sabe" o que é cada item por conhecimento prévio do jogo. É puramente correspondência de imagem contra o que você mesmo rotulou. Sem rótulos, nada é reconhecido.

**Detecção automática do painel (botão "Detectar painel automaticamente"):** antes exigia recortar a screenshot rente à grade do stash antes de importar. Agora, opcionalmente, a ferramenta pode localizar o painel sozinha dentro de uma screenshot maior (a janela do jogo inteira), medindo uma propriedade real dos pixels: a grade do stash desenha uma borda entre cada célula num espaçamento exatamente periódico, diferente de qualquer outra coisa na tela (mundo do jogo, outras partes da interface), que não se repete desse jeito. O método (autocorrelação sobre o perfil de bordas de cada linha/coluna) mede essa periodicidade nas colunas e nas linhas da imagem separadamente, confere que as duas medições concordam (células do stash são quadradas em pixels de tela numa mesma escala de UI) e retorna o retângulo estimado junto com um sinal de confiança — nunca um palpite inventado, sempre uma medição sobre os pixels que estão de fato na imagem. O retângulo sugerido aparece numa prévia antes de ser usado: confira-o (ou clique em "Usar a imagem inteira" para descartá-lo) antes de clicar em "Detectar ícones" — é uma sugestão de recorte, nunca aplicada silenciosamente. Quando a imagem não tem um padrão de grade regular o suficiente (screenshot de baixa qualidade, grade não visível, etc.), a ferramenta avisa em vez de adivinhar, e o recorte manual de antes continua funcionando normalmente.

**Requisitos para funcionar bem:**

- Todas as screenshots usadas precisam estar no mesmo nível de zoom/escala de UI do jogo. Um ícone do mesmo item capturado em outra escala gera um hash diferente e não vai bater — isso não é um bug a corrigir automaticamente, é como funciona um hash perceptual baseado em pixels. Essa mesma premissa (células quadradas numa escala de UI fixa) é o que a detecção automática do painel usa para conferir suas próprias medições.
- O catálogo fica salvo no mesmo banco SQLite (tabelas `icon_catalog` e `detected_icons`), então cresce com o uso: quanto mais você rotula, menos precisa rotular depois, porque os itens mais comuns (moedas, bases populares de MF, etc.) tendem a se repetir muito entre as ~50 abas.
- O limiar de correspondência (distância de Hamming ≤ 6 em 64 bits) foi escolhido por ser o mesmo já usado para duplicata visual de imagem inteira, não por ter sido validado contra screenshots reais do jogo — se você perceber falsos positivos (ícones diferentes sendo confundidos) ou falsos negativos (o mesmo ícone não sendo reconhecido), isso é esperado até ser calibrado com dados reais, e vale reportar para ajustar o valor.

## Região de OCR (recorte do tooltip)

OCR de uma screenshot inteira lê bastante ruído de ícones sem texto algum (ver "Limitações importantes" acima), o que atrapalha tanto o texto reconhecido quanto a confiança reportada pelo Tesseract no que realmente importa: o tooltip do item, quando um está visível na captura. O botão "Região de OCR" deixa configurar, opcionalmente, um recorte a ser aplicado antes do OCR rodar em cada imagem importada:

1. Selecione uma screenshot já importada como referência (onde o tooltip apareça onde costuma aparecer nas suas próprias capturas).
2. Arraste um retângulo sobre a prévia, cobrindo a área do tooltip.
3. Clique em "Testar OCR nesta região" para conferir o texto reconhecido e a confiança antes de decidir salvar.
4. Clique em "Salvar região" — a partir daí, toda nova importação (com OCR ativado) recorta cada imagem para essa região antes de rodar o Tesseract. "Usar a imagem inteira" remove a região salva e volta ao comportamento anterior (OCR na imagem inteira).

**O que isso não é:** diferente da detecção automática do painel do stash (ver "Detecção automática do painel" acima), isto **não é** uma detecção automática do tooltip — um tooltip não tem uma estrutura fixa e repetida nos pixels para medir (ele pode aparecer em qualquer posição da tela, dependendo de onde estava o cursor quando a screenshot foi tirada), diferente da grade do stash, que é genuinamente periódica. O que se salva aqui é um retângulo fixo (como fração da imagem, não em pixels — assim continua fazendo sentido mesmo que uma screenshot futura tenha outra resolução), reaplicado a toda importação futura. Isso só funciona bem quando o seu próprio jeito de capturar a tela é consistente de uma vez para a outra (mesma resolução/escala, tooltip aparecendo sempre perto do mesmo lugar); se isso variar, ajuste ou remova a região salva.

## Categorização e sugestão de preço

**Categorização (`category`, sempre ativa, sem rede):** calculada no momento da importação, a partir só de campos que o próprio texto colado do jogo já traz (`Rarity`, `Item Class`) e, para únicos, do catálogo opcional de únicos. Não é um julgamento de valor ("bom"/"ruim") — é só uma etiqueta para filtrar e agrupar. Veja `classify_item()` em `core.py` para as regras exatas.

**Sugestão de preço (botão "Consultar preço (poe.ninja)", opcional, precisa de internet):**

- Usa só a API pública, somente leitura, do [poe.ninja](https://poe.ninja/docs/api) — sem login, sem POESESSID, sem nenhuma credencial de conta. O projeto nunca envia dados de itens para fora, só consulta preços agregados publicamente.
- Cada consulta sempre volta com um status explícito em vez de tentar adivinhar: `"sem_nome"` (não havia nome extraído para aquele registro), `"tipo_nao_mapeado"` (esse tipo de item ainda não está mapeado para uma categoria do poe.ninja — inclui todo item Raro, que o poe.ninja não precifica por catálogo), `"nao_encontrado"` (o tipo é suportado, mas não há esse nome exato nos dados atuais do poe.ninja para a liga escolhida) ou `"ok"` (preço encontrado). Nunca trata "sem dado" como preço zero.
- Únicos (arma, armadura, acessório, flask, joia, relíquia, tincture), mapas (normais e únicos), gemas e moedas/fragmentos são suportados via o endpoint de estoque do poe.ninja (`stash/current/.../overview`). Cartas de divinação, óleos, fósseis, essências, scarabs, omens e tattoos são suportados via o endpoint de câmbio (`exchange/current/overview`), que usa um formato de resposta diferente (valor em `lines[].primaryValue`, nome resolvido por uma lista `items` separada, documentado pelo próprio poe.ninja como "o preço, expresso na moeda de referência primária" — conferido ao vivo que essa moeda primária é sempre Chaos Orb nas categorias usadas aqui, senão o item é reportado como não encontrado em vez de presumir a unidade errada).
  - **Por que cartas/óleos/fósseis/essências/scarabs/omens/tattoos precisam de uma segunda tentativa:** no texto do próprio jogo, essências/fósseis/óleos/omens/tattoos têm exatamente o mesmo "Item Class: Stackable Currency" de uma moeda comum, e scarabs têm o mesmo "Item Class: Map Fragments" de um fragmento de mapa de verdade (conferido contra dados reais — RePoE para essência/fóssil/óleo, páginas reais do poedb.tw para omen/tattoo — uma Orb of Chaos, um Glyphic Fossil e um Omen of Whittling têm o item_class idêntico). Não dá para diferenciar só pelo Item Class sem adivinhar pelo nome do item, então a ferramenta tenta primeiro o catálogo já mapeado (moeda/fragmento comum) e só tenta o catálogo de câmbio correspondente (Essência → Fóssil → Óleo → Omen → Tattoo, ou Scarab) quando essa primeira consulta não encontra nada — cada tentativa é uma consulta real e verificável, nunca um palpite pelo nome. (Vale notar: no Path of Exile 2 os omens têm sua própria Item Class; confirmado que essa distinção não existe na Liga Standard do PoE1, que é o que este projeto cobre.)
  - **Relíquias** (Small/Medium/Large Relic) e **tinctures** são mapeados direto pelo Item Class — cada um tem uma classe própria e inconfundível no jogo (ex.: "Item Class: Tinctures", confirmado contra um payload real da API oficial da GGG). Só a raridade Única é precificada pelo poe.ninja nessas categorias; uma tincture Normal/Mágica retorna `"tipo_nao_mapeado"`, igual a um item Raro.
  - **Cluster jewels continuam deliberadamente fora da sugestão de preço.** Elas compartilham o mesmo "Item Class: Jewels" de uma joia comum, então dá pra dizer que é uma cluster jewel, mas isso não resolve o problema real: uma consulta ao vivo no overview de estoque do poe.ninja para `type=ClusterJewel` mostra que cada linha é identificada pelo texto do notable conferido (ex.: "3% increased effect of Non-Curse Auras from your Skills") mais a contagem de passivas (ex.: "6 passives") — nunca pelo nome aleatório (de raridade Rara) que o item realmente tem. A busca por nome que este projeto já usa para outros itens não tem como encontrar uma correspondência real nesse esquema; precificar cluster jewels de verdade exigiria primeiro extrair o notable e a contagem de passivas como campos estruturados do texto do item, o que o parser ainda não faz — então, em vez de uma integração que nunca encontraria nada, isso fica explicitamente fora de escopo por enquanto.
- Respostas são guardadas em cache local (tabela `price_cache`, chave liga+tipo) por 20 minutos, porque o próprio poe.ninja só atualiza esses dados a cada ~15 minutos — consultar de novo antes disso não traria nada novo e só geraria tráfego desnecessário na API pública deles. Por isso, consultar várias linhas do mesmo tipo (ex.: vários únicos de arma) de uma vez dispara só uma requisição de rede, não uma por item.
- O preço é sempre mostrado como estimativa (`price_status`, `price_chaos`, `price_divine`, `price_checked_at` no banco e no CSV exportado) — nunca uma garantia de venda. Ver "Limitações importantes" acima.

## Sugestão de craft

Botão "Sugestão de craft (RePoE)" (opcional, precisa de internet): para o item selecionado, lista os afixos (prefixos e sufixos) tecnicamente possíveis na base dele.

**Como funciona:** busca ao vivo, da própria API do GitHub, os datasets públicos do [RePoE](https://github.com/brather1ng/RePoE) (`mods.min.json`, `base_items.min.json` — dados minerados do jogo pela comunidade, nunca arte/ícones, e nunca incluídos neste repositório). Encontra a base pelo nome extraído (ex. "Leather Belt"), pega as tags dessa base (ex. `belt`, `default`) e lista todo afixo de craft aberto (`generation_type` prefixo/sufixo, domínio `item`, não exclusivo de essência) cujo peso de spawn para alguma dessas tags seja maior que zero — **a presença da tag no mod não basta**: um mesmo mod pode listar uma tag com peso 0, o que significa explicitamente "não nasce aqui" (verificado contra os dados reais do RePoE ao construir esta função).

**Filtro por nível do item:** quando o texto colado traz a linha "Item Level: N" (extraída automaticamente para a coluna `item_level` na importação), a lista já exclui os mods cujo `required_level` seja maior que esse valor — diferente do peso de spawn (que é só "possível, mas quão provável não se sabe"), o nível mínimo de um mod é um corte binário real do jogo: abaixo dele, o mod simplesmente não pode rolar. Se o item_level não foi extraído (texto incompleto, registro de antes dessa versão, etc.), a tela avisa que a lista não está filtrada por nível em vez de presumir um valor.

**Texto legível dos stats:** cada mod mostra, sempre que possível, o texto exato do jogo (ex. "Adds 5-10 to 20-30 Fire Damage", "5-10% increased Flask Life Recovery rate") em vez do id bruto do RePoE — usando ao vivo o próprio dataset de tradução do RePoE (`stat_translations.min.json`), a mesma lógica condicional que o jogo usa (faixas, "aumentado" vs. "reduzido", múltiplos stats combinados em uma linha como o "Adds X to Y" de dano). Quando um stat não pode ser traduzido com confiança (id desconhecido, ou um `index_handler` do RePoE que esta função ainda não reconhece), essa linha especificamente volta a mostrar o id bruto + faixa numérica — nunca um palpite; o resto do mod continua traduzido normalmente.

**A janela tem quatro abas**, cada uma cobrindo um jeito diferente de conseguir um mod — três são garantias reais, não "possíveis":

- **Afixos abertos** — a lista de possíveis descrita acima.
- **Essências** — toda essência que tem um mod garantido para esta base, segundo o dataset `essences.min.json` do RePoE, que mapeia cada essência direto para o mod_id exato que ela força por classe de item (ex.: usar "Muttering Essence of Anger" num Belt sempre força o mesmo mod — conferido ao vivo contra o dado real). Diferente dos afixos abertos, isso **é** uma garantia, não uma possibilidade. A "Remnant of Corruption" (a única entrada do dataset sem nenhum mod real) nunca aparece na lista. O campo `item_level_restriction` de cada essência é mostrado como o RePoE traz, mas **não é usado como filtro**: fontes da comunidade divergem sobre se é um nível mínimo ou máximo, e esta ferramenta prefere mostrar o número sem filtrar a arriscar filtrar na direção errada.
- **Bancada de crafting** — toda opção da bancada (Jun, Niko, etc.) que adiciona um mod explícito fixo a esta base, segundo `crafting_bench_options.min.json` do RePoE, com o custo em moeda já resolvido para o nome de exibição. Também é uma garantia (pelo custo mostrado), não uma possibilidade — e só cobre a ação "adicionar mod explícito"; outras ações da bancada (trocar número de soquetes, encantamentos, remover mod craftado) ficam de fora por não serem sobre "qual afixo eu poderia conseguir".
- **Fósseis** — escolha um fóssil na lista para ver: (a) os mods que ele sempre adiciona (`forced_mods`, ex. o soquete abissal do Hollow Fossil); (b) se o fóssil sequer **pode** ser usado nesta base (`allowed_tags`/`forbidden_tags` do fóssil contra as tags da base — ex. o Hollow Fossil só pode ser usado em armas/elmos/botas/luvas/armaduras do torso, nunca num cinto, conferido ao vivo); e (c) cada afixo aberto marcado como "reforçado", "suprimido" ou "inalterado", comparando as tags semânticas do próprio mod (`implicit_tags`, ex. "attack", "caster", "fire") contra as tags que o fóssil reforça/suprime. **Esse terceiro ponto é deliberadamente qualitativo, nunca um peso recalculado ou uma probabilidade** — a fórmula exata que o jogo usa para combinar esses pesos não está documentada em nenhuma fonte que esta ferramenta pôde conferir ao vivo, então mostrar um número aqui seria inventar precisão que não existe.

**O que isso ainda não modela (de propósito, para não inventar certeza onde não há):**
- **Peso relativo real entre afixos concorrentes na lista de afixos abertos.** O app mostra o peso bruto do spawn_weight, não uma porcentagem de chance — isso exigiria conhecer o pool completo de mods concorrentes na mesma "família" e as restrições da liga atual.
- **A fórmula exata de combinação de pesos dos fósseis** (ver acima) e **corrupção** (mods exclusivos de corrupção em itens não-essência).
- **Metacrafts além do citado acima** (multimod, "não pode rolar mods de ataque/feitiço" como craft avulso em vez de tag de fóssil, etc.).
- Mods exclusivos de essência (`is_essence_only`) continuam explicitamente excluídos da lista de afixos abertos — eles só aparecem na aba "Essências".
- **Nomes de base ambíguos.** O RePoE tem ~340 nomes de base repetidos entre variantes distintas (principalmente talismãs e watchstones). Quando isso acontece, a ferramenta nunca escolhe uma variante arbitrariamente: une as tags de todas as variantes encontradas e avisa explicitamente na tela ("N bases distintas... a lista é a união").
- Os dados do RePoE ficam em cache local por até 24h (são dados de patch do jogo, não de mercado) — há um botão "Forçar nova busca" na janela de sugestão para quando uma liga nova muda o conteúdo.

## Conversor de moeda

Botão "Conversor de moeda (poe.ninja)" (opcional, precisa de internet): converte uma quantidade de uma moeda/fragmento para outra (ex.: "2 Divine Orb para Exalted Orb"), usando o mesmo `chaosEquivalent` já usado na sugestão de preço.

**Por que isso não é uma ferramenta de flip/arbitragem:** o poe.ninja também expõe campos `pay`/`receive` por moeda (uma espécie de preço de compra/venda separado), que uma calculadora de flip de verdade precisaria. Mas a documentação oficial do poe.ninja não define a unidade exata nem a relação desses campos com o `chaosEquivalent` — e, ao testar contra uma resposta real da API durante a construção desta ferramenta, encontrei um caso (Exalted Orb) onde simplesmente inverter o valor de `pay` **não** reproduzia o `chaosEquivalent` da mesma moeda (funcionava para Divine Orb, mas não para Exalted Orb). Como não dá para confiar nessa relação de forma consistente com o que está documentado, o conversor usa só o `chaosEquivalent` (que o poe.ninja documenta como "valor estimado em Chaos Orbs") dos dois lados — uma conversão de referência pelo preço médio, não um cálculo de lucro. Ele não considera o spread entre comprar e vender, nem a liquidez dos anúncios.

## Sincronização via API oficial da GGG (opcional)

Botão "Conectar conta PoE (API oficial)" (opcional, precisa de internet e de uma conta PoE). Diferente de todo o resto do app, **este recurso lê a sua conta de verdade** — por isso todo o cuidado abaixo, e por isso ele nunca roda sozinho: só age quando você clica em "Conectar conta PoE" ou em "Sincronizar agora".

**Como funciona:** login OAuth2 oficial (Authorization Code + PKCE, fluxo de "cliente público"), exatamente como documentado pela própria GGG em https://www.pathofexile.com/developer/docs/authorization. Abre o navegador do sistema para você logar na GGG normalmente; um servidor local temporário (`http://127.0.0.1:<porta>/callback`) captura só o retorno do login. Nunca usa POESESSID, nunca pede sua senha, e o projeto nunca vê sua senha.

**Pré-requisito: um `client_id` já registrado.** Em checagem feita ao construir este recurso (não presumida), a GGG está atualmente **sem aceitar novos registros de app de terceiros** ("We are currently unable to process new applications", na própria página de docs). Ou seja: você precisa já ter um `client_id` registrado de antes desse bloqueio — este app não registra um para você, e não há nada a fazer aqui se você não tiver um.

**O que é sincronizado:** todas as abas de stash da liga informada (`account:stashes`) e/ou todos os itens de todos os personagens — equipamento, inventário, rucksack e joias (`account:characters`). Cada item vira um registro igual a qualquer outro importado por screenshot/texto — mesma categorização, mesma sugestão de preço, mesma sugestão de craft — mas com alguns campos a mais que só a API oficial dá com certeza (não inferidos/OCR): `identified`, `corrupted`, `stack_size` e o id interno do item na GGG (`ggg_item_id`, usado para reconhecer quando o mesmo item já foi importado antes ou mudou de lugar).

**Onde as credenciais ficam:** o `client_id`, o e-mail de contato e os tokens de acesso/renovação ficam **só no seu banco SQLite local** (mesmo arquivo de sempre — ver "Banco de dados" abaixo). Nunca são enviados a nenhum lugar além da própria GGG, nunca aparecem em log, e nunca são incluídos em nenhum commit/PR deste repositório.

**Limitações e termos de uso (conforme a documentação oficial da GGG, verificada ao construir isto, não presumida):**
- **Sem automação.** Os termos da GGG proíbem uso automatizado/não supervisionado da API — por isso não há (e não haverá) agendamento/sincronização periódica aqui; é sempre um clique seu.
- **Sem uso comercial**, e o app precisa exibir o aviso "Este produto não é afiliado nem endossado pela Grinding Gear Games de forma alguma" (mostrado na própria janela de sincronização).
- Tokens de um cliente público duram cerca de 10h (acesso) / 7 dias (renovação); a renovação é feita automaticamente quando preciso, mas expirado sem token de renovação válido exige logar de novo.
- **A "Item Class" não existe como campo na API oficial** (confirmado na própria referência da GGG) — diferente do texto colado do jogo, que tem uma linha "Item Class:". Por isso, para itens vindos da API, a classe é resolvida a partir do `baseType` exato via o dataset público do RePoE, o que é, na prática, mais confiável que a linha "Item Class:" que o OCR às vezes erra ou uma screenshot cortada esconde.
- A raridade de Gemas/Moedas/Cartas de Divinação/Itens de Missão vem do campo `frameType` (oficialmente "depreciado" pela GGG, mas ainda o único sinal documentado para essas categorias — o campo novo `rarity` só cobre Normal/Mágico/Raro/Único). Qualquer `frameType` fora desses quatro valores mapeados (ex. itens muito novos como Necropolis/Gold) fica sem raridade reconhecida em vez de adivinhada — o item ainda é importado e fica visível no catálogo, só sem categoria.

## Receitas de vendor e itens de baixo valor

Botão "Receitas de vendor / baixo valor". Funciona **100% offline**, só lendo o que já está no banco local — não faz nenhuma chamada de rede própria.

**Conjunto raro completo (receita do Caos / Regal):** verificado ao construir este recurso contra a wiki oficial da comunidade (pathofexile.fandom.com/wiki/Vendor_recipe_system) e cruzado com poedb.tw, não presumido de memória — receitas de vendor já mudaram ao longo da história do jogo. Regra exata: todos os itens devem ser **Raros**, não **Corrompidos** (corrompido exclui de praticamente toda receita de vendor — regra estável, não muda por patch), e formam um conjunto com: elmo, peitoral, luvas, botas, cinto, amuleto, 2 anéis, e a posição de arma preenchida de uma destas três formas — uma arma de duas mãos, OU uma arma de uma mão + escudo, OU duas armas de uma mão (dual wield). **Aljava (quiver) fica de fora do conjunto** (confirmado no poedb.tw). Nível de item 60–74 vira Chaos Orb; 75–100 vira Regal Orb (a tela mostra, para cada faixa, quantos conjuntos completos já dá pra montar com o catálogo atual e qual posição está faltando). A contagem da posição de arma é uma **estimativa gulosa** (emparelha escudo com arma de uma mão primeiro, já que escudo só serve para essa combinação; depois junta duas de uma mão; nunca garante ser o empacotamento ótimo perfeito, mas nunca superestima).

**Receita de moeda por qualidade:** gemas, frascos (tinturas incluídas), armas e armaduras com qualidade suficiente vendem por uma moeda correspondente — um item isolado com >=20% de qualidade, ou vários itens da mesma categoria somando >=40%. Verificado ao vivo contra a página de receitas do poedb.tw e um guia datado de 2026 (timesaver.gg) para o patch atual — nenhum dos dois exige raridade específica; uma lista antiga (de fórum, anterior a 2026) afirmava que a versão de item isolado só funciona com itens brancos (Normal), o que contradiz as duas fontes mais recentes e foi tratado como desatualizado. Tinturas recebem qualidade do mesmo Glassblower's Bauble que os frascos (confirmado no poewiki.net) e entram no mesmo balde. Mapas têm uma receita equivalente (Cartographer's Chisel) fora do escopo implementado aqui. A contagem "combinável" usa uma **estimativa gulosa** (maior qualidade primeiro) para formar lotes de >=40% — um lower bound, nunca um empacotamento ótimo garantido, mesma honestidade da estimativa de conjunto de armas acima.

**Receita de evolução de flask:** 3 flasks da mesma base exata (ex. "Small Life Flask") → 1 flask do próximo tier da família (ex. "Medium Life Flask"). Ao contrário do que uma versão anterior deste texto presumia, essa receita **não** depende de qualidade nenhuma — só foi descoberto ao pesquisar de verdade para esta tarefa, não presumido. Também não exige que os 3 itens compartilhem raridade (um guia específico aponta isso como mal-entendido comum: misturar Normal/Mágico/Raro funciona, e o resultado sempre sai Normal) — essa afirmação específica se apoia em uma fonte só, não em várias cruzadas como o resto deste recurso, então vale mais cautela e conferência no jogo se isso importar para você. A ordem dos tiers dentro de cada família e o teto documentado (frascos de Vida/Mana combinam até produzir um Sanctified; Divine e Eternal nunca são produzíveis por combinação, conforme poedb.tw/poewiki.net) foram verificados contra o próprio `base_items.min.json` do RePoE (campo `drop_level`, ordenado), não de memória. **Lacuna conhecida:** um frasco Mágico com afixos rolados nunca é contado aqui — o parser de texto colado (`core.parse_item_text`) não consegue separar a base de um item Mágico do seu nome completo com afixos, e cai de volta para o Item Class genérico ("Life Flasks") em vez do tier exato; isso afeta qualquer item Mágico neste projeto, não só frascos.

Ambas as receitas foram desbloqueadas pelo `core.py` agora extraindo a porcentagem de qualidade do item (linha "Quality: +20% (augmented)", incluindo a variante de qualidade dividida como "Quality (Attack Modifiers): +20%") tanto do texto colado/OCR quanto do texto sintetizado a partir da API oficial (ver "Categorização e sugestão de preço" acima para como esse texto sintetizado funciona).

**Itens de baixo valor:** só olha para registros que **já têm** uma sugestão de preço bem-sucedida (`Consultar preço` rodado antes) abaixo de um limite em chaos que você define na própria tela (padrão: 1). Nunca dispara uma nova consulta de preço sozinho. Itens Raros nunca entram nessa lista — o poe.ninja não precifica raros, e um raro que serve para a receita de conjunto vale mais junto do que precificado sozinho (é coberto pela seção acima).

Como tudo aqui, é só informação para você decidir — nada aqui vende, descarta ou marca nada automaticamente.

## Importar build do Path of Building

Botão "Importar build (Path of Building)". Aceita tanto o código de importação bruto (o texto que o próprio PoB gera em "Import/Export Build" → "Generate") quanto um link do pobb.in ou pastebin.com — um link é resolvido para o endpoint de texto puro do próprio site (`pobb.in/<id>/raw`, `pastebin.com/raw/<id>`) antes de decodificar.

**Formato de decodificação** (verificado ao construir isto contra uma biblioteca de código aberto real e funcional — `ppoelzl/PathOfBuildingAPI` —, não presumido de memória, já que é um formato interno do PoB e não documentado oficialmente pela GGG): base64 URL-safe (`-`/`_` no lugar de `+`/`/`) seguido de `zlib.decompress` com cabeçalho zlib padrão. Um código colado sem o `=` de preenchimento no final (comum em textos copiados de fórum/Discord) é corrigido automaticamente antes de decodificar.

**O que é mostrado:** cada `<ItemSet>` do build (há builds com mais de um, ex. "Leveling" e "Endgame" — um seletor deixa trocar entre eles) e, para cada posição de equipamento, se o item já está no seu catálogo:
- **Únicos:** conferidos por nome exato (sem diferenciar maiúsculas/minúsculas) contra os registros já catalogados — "Você tem" ou "Falta", uma checagem real e acionável.
- **Raros, mágicos e normais:** **nunca** marcados como "você tem" — dois raros da mesma base podem ter mods completamente diferentes, então aparecem só como informação (qual base o build pede), deixando claro que não dá pra confirmar posse só pelo nome.

Sockets de joia abissal (`Abyssal Socket`) dentro de cada posição são ignorados no relatório — são um encaixe de joia, não uma peça de equipamento.

**Gemas do conjunto de habilidades ativo** (segunda lista na mesma janela): lista cada gema (principal/ativa ou suporte) do `<SkillSet>` ativo do build e se ela já está no catálogo, pelo mesmo princípio de nome exato dos únicos acima — **"Você tem"/"Falta" conferem só o nome da gema, nunca o nível ou a qualidade** (o parser de texto colado deste projeto ainda não extrai nível/qualidade de gema — ver "Próximas etapas"). Um `<Skill>` cuja habilidade vem de outra coisa que não uma gema encaixada (um item único, um nó da árvore de passivas, uma skill inata de minion) é identificado pelo atributo `source` do próprio XML do PoB e fica de fora da lista inteira — não existe gema física pra possuir ali. Gemas repetidas em mais de um grupo de sockets do mesmo conjunto de habilidades aparecem só uma vez. **`activeSkillSet` é resolvido pelo atributo `id` do `<SkillSet>`, não pela posição na lista** — verificado ao vivo contra o código-fonte real do Path of Building (Community Fork) especificamente porque esse detalhe é diferente do `activeItemSet`/`<ItemSet>` (que usa posição), e presumir o mesmo padrão dos dois silenciosamente seria fácil de errar.

## Possíveis duplicatas de item

Botão "Possíveis duplicatas de item" (sem rede, só lê o banco local): agrupa registros que provavelmente são o mesmo item físico visto em mais de uma screenshot/importação — por exemplo, a mesma aba fotografada de novo, ou um item que aparece em dois lotes de importação diferentes.

**Como funciona:** agrupa por `(raridade, nome do item, base, nível do item, identificado, corrompido)`, comparando sem diferenciar maiúsculas/minúsculas. **Só considera Únicos e Raros.** Normal, Mágico, Moeda, Gema, Carta de divinação e Mapa nunca entram nessa checagem de propósito — ter vários do mesmo tipo comum (muitos Cintos de Couro, muitos Pergaminhos de Portal, várias cópias da mesma gema) é completamente normal, e incluir essas raridades aqui inundaria o relatório com itens que não são duplicatas entre si.

**O que isso não faz:** nunca apaga nem mescla registros sozinho — é só uma lista de candidatos pra revisão. Um botão "Excluir registro selecionado" permite remover manualmente o registro extra do catálogo depois de conferir (pede confirmação antes); isso só remove a linha do banco — **o arquivo original na sua pasta nunca é apagado**.

**Limitação por design, não descuido:** se o nível do item não foi extraído num dos dois registros (recorte que não capturou a linha "Item Level:", ou uma importação antiga), os dois não são agrupados — a função só deixa de reportar candidatos, nunca inventa uma correspondência que não consegue sustentar. `identificado`/`corrompido` só são preenchidos hoje para itens vindos da sincronização oficial da GGG (o texto colado via OCR não carrega essa informação), então para um catálogo só de screenshots esse campo não adiciona nem remove nada da comparação.

## Banco de dados

- Windows: `%LOCALAPPDATA%/PoEStandardAuditor/auditor.sqlite3`
- Linux: `~/.local/share/poe-standard-auditor/auditor.sqlite3`

Bancos criados pela versão anterior (MVP 0.1 original) são migrados automaticamente na primeira abertura: as colunas novas são adicionadas sem apagar nenhum registro existente. As tabelas do reconhecimento de ícones (`icon_catalog`, `detected_icons`), de cache de preço (`price_cache`) e de cache de dados de craft (`craft_data_cache`) são aditivas: só são criadas quando você usa essa função pela primeira vez, sem afetar bancos que nunca a usaram.

## Testes

```bash
python -m unittest discover -s tests -v
```

## Próximas etapas (mapeadas às prioridades do projeto)

1. **Reconhecimento visual de itens e únicos** — implementado via catálogo construído pelo próprio usuário (ver "Reconhecimento visual de ícones" acima), não via biblioteca de referência de terceiros — essa decisão de licenciamento/hospedagem de ícones continua não sendo necessária, porque o projeto nunca baixa nem redistribui arte do jogo. Também implementada a detecção automática dos limites do painel do stash dentro de uma screenshot maior (botão "Detectar painel automaticamente", via autocorrelação sobre a periodicidade real da grade — ver "Detecção automática do painel" acima), sempre como sugestão revisável, nunca aplicada silenciosamente; o recorte manual anterior continua disponível. Falta: calibração do limiar de correspondência de ícone com screenshots reais (hoje usa o mesmo valor do hash de imagem inteira, não validado em dados reais do jogo), e agrupar a mesma raridade/borda visual como pista extra de correspondência.
2. **OCR de screenshots de stash** — OCR funciona e reporta confiança real. Também implementado: recorte de região antes do OCR (botão "Região de OCR" — ver "Região de OCR (recorte do tooltip)" acima), como um retângulo salvo e reaplicado a cada importação, não uma detecção automática do tooltip (que não tem estrutura fixa nos pixels para medir, diferente da grade do stash).
3. **Detecção de duplicatas** — duplicata exata (SHA-256) e candidato a duplicata visual (hash perceptual) implementados. Agrupar itens repetidos que aparecem em registros diferentes (mesma aba ou não) também implementado, via correspondência de nome/base/nível de item para Únicos e Raros (ver "Possíveis duplicatas de item" acima) — não tenta agrupar Normal/Mágico/Moeda/Gema/Carta de divinação/Mapa, de propósito.
4. **Catálogo de mods e itens legacy, com evidências históricas** — implementado de forma honesta quanto ao que é e o que não é possível (ver "Itens legacy" acima): o mecanismo existe (catálogo de padrões fornecido pelo usuário + sinalização na tabela + confirmação manual de `legacy_status`), mas o projeto **não fabrica nem fornece** nenhum dado histórico verificado, porque uma fonte automatizável e confiável foi procurada e não existe a partir daqui — a poewiki tem o dado certo mas bloqueia acesso automatizado (mesmo via API), e as alternativas acessíveis (poedb.tw, RePoE) não têm o dado estruturado necessário ou não têm o dado nenhum. Populá-lo com entradas reais continua sendo responsabilidade do usuário.
5. **Cruzamento do inventário real com builds MF, bosses e conteúdo geral** — implementado via importação de código/URL do Path of Building (ver "Importar build do Path of Building" acima), em vez de uma lista própria em YAML. Cobre a checagem de únicos por posição de equipamento (tem/falta), mostra a base pedida para raros/mágicos como informação (nunca como posse confirmada), e cruza as gemas de skill/suporte do conjunto de habilidades ativo do build (tem/falta por nome exato, sem conferir nível/qualidade).
6. **Categorização, sugestão de preço, sugestão de craft e conversor de moeda** — categorização (`category`) e sugestão de preço via poe.ninja implementadas, cobrindo moedas/fragmentos, mapas, gemas, únicos (incluindo relíquias e tinctures) e (via o endpoint de câmbio) cartas de divinação/óleos/fósseis/essências/scarabs/omens/tattoos; sugestão de craft sobre a base do item implementada via dados ao vivo do RePoE, já filtrada pelo `item_level` real do item quando ele é extraído do texto colado, agora com abas para essências, bancada de crafting (ambas garantias, não possibilidades) e fósseis (efeitos garantidos + indicação qualitativa de reforço/supressão); conversor de moeda/fragmento pelo preço médio (ver "Categorização e sugestão de preço", "Sugestão de craft" e "Conversor de moeda" acima). Tradução dos stats de craft para o texto legível do jogo implementada via o dataset de tradução do RePoE, com fallback ao id bruto + faixa quando a tradução não pode ser feita com confiança (ver "Sugestão de craft" acima). Falta: cluster jewels na sugestão de preço — deliberadamente não implementado, porque o poe.ninja identifica essas linhas pelo notable/contagem de passivas, não pelo nome (aleatório) do item, então a busca por nome deste projeto não teria como encontrar uma correspondência real (ver "Categorização e sugestão de preço" acima); a fórmula exata de peso dos fósseis e metacrafts como multimod (deliberadamente não modelados — ver "Sugestão de craft" acima); e uma calculadora de flip/arbitragem de verdade — deliberadamente não implementada, porque os campos `pay`/`receive` do poe.ninja que ela precisaria não são documentados de forma confiável (ver "Conversor de moeda" acima para o caso concreto que motivou essa decisão).
7. **Compatibilidade Windows/Linux e baixo consumo de recursos** — a importação agora roda em thread separada com barra de progresso, para não travar a interface nem acumular um lote inteiro na memória da UI em importações grandes (milhares de arquivos). A busca de duplicata visual, que antes comparava cada imagem nova contra todas as já importadas (custo quadrático), agora usa um índice em memória (BK-tree, reconstruído uma vez por chamada de importação) em vez de refazer essa varredura completa a cada imagem. Medido localmente: numa coleção "em cluster" (o caso real — muitas screenshots compartilham o mesmo fundo/UI do inventário), isso ficou em torno de 1,5–2x mais rápido que a varredura linear em lotes de alguns milhares de imagens; não é uma solução mágica (o ganho depende de quão parecidas as imagens realmente são entre si, e o custo por nó em Python ainda pesa), mas é uma melhoria real e testada para o uso real da ferramenta.

8. **Sincronização via API oficial da GGG (login OAuth2 + stash/personagens)** — implementada (ver a seção dedicada acima).
9. **Receitas de vendor conhecidas e itens de baixo valor** — implementado para a receita de conjunto raro completo (Chaos/Regal), a receita de moeda por qualidade (gemas/frascos+tinturas/armas/armaduras), a receita de evolução de tier de flask, e para sinalização de itens já precificados abaixo de um limite (ver "Receitas de vendor e itens de baixo valor" acima). A extração de qualidade do item (`quality`) foi adicionada ao `core.py` e ao conversor da API oficial para desbloquear as duas receitas de qualidade.

**Não há classificação automática de legacy nesta versão.** O objetivo do MVP é construir uma base de dados rastreável sem alterar os itens nem depender de acesso privado à conta (exceto, de forma explicitamente opt-in, pela sincronização via API oficial descrita acima).
