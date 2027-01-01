# PoE Standard Inventory Auditor — MVP

Ferramenta local e offline-first para catalogar screenshots de stash e textos de itens do Path of Exile 1 Standard.

## O que esta versão faz

- Importa imagens em lote: PNG, JPG/JPEG, WEBP, BMP e TIFF.
- Calcula SHA-256 para identificar arquivos repetidos (duplicata **exata**).
- Calcula um hash perceptual leve ("average hash") por imagem e sinaliza candidatos a duplicata **visual** (quase idêntica, mas não byte a byte) para revisão manual — nunca remove ou mescla registros sozinho. Veja "Limitações importantes" abaixo: é um heurístico grosseiro, não um reconhecedor de itens.
- Registra imagens e textos em SQLite local, com a importação rodando em segundo plano (thread separada) para não travar a interface em lotes grandes.
- Marca cada registro com a aba de origem (`source_tab`): ao importar uma pasta, o nome da pasta vira a aba — o fluxo recomendado é uma pasta por aba de stash (ex.: `Tab01_Uniques/`, `Tab02_Currency/`).
- Importa arquivos TXT com texto de item copiado do jogo (Ctrl+C).
- Extrai campos preliminares (raridade, nome, base) reconhecendo os layouts de Normal, Magic, Rare, Unique, Gem, Currency, Divination Card e Quest Item — cada rarity tem uma estrutura diferente no texto colado pelo jogo, e a versão anterior só tratava corretamente o layout de Unique.
- OCR opcional usando Tesseract + Pillow + pytesseract, com **confiança real** lida da própria saída do Tesseract (`image_to_data`), não estimada — um resultado com baixa confiança fica marcado como tal (`ocr_confidence`: `high`/`medium`/`low`/`empty`) em vez de ser tratado como leitura confiável. Texto e confiança vêm da mesma passada do Tesseract (não roda o reconhecimento duas vezes por imagem).
- Catálogo opcional de nomes de únicos (`known_unique_match`): se você fornecer um JSON próprio (ver "Catálogo de únicos" abaixo), o nome extraído é comparado contra ele — só confirma a correspondência quando a raridade extraída é Unique e, se o catálogo tiver registrado uma base para aquele nome, a base extraída bate com ela. Sem esse arquivo, o campo nunca é preenchido — o projeto não inclui nenhuma lista de itens pré-carregada.
- **Reconhecimento visual de ícones, a partir de um catálogo que você mesmo constrói** (botão "Reconhecimento visual de ícones"): divide uma screenshot já importada (recortada rente à grade do stash) em células de grade (12x12, 24x24 ou um tamanho personalizado), calcula um hash perceptual por célula e compara contra um catálogo local de ícones que você rotula manualmente, ícone por ícone, na própria interface. Uma vez rotulado, qualquer outro ícone (nesta ou em screenshots futuras) que hashear perto o suficiente é reconhecido automaticamente, sem precisar copiar o texto do item. Nenhuma imagem de ícone de terceiros é baixada, incluída ou redistribuída por este projeto — ver "Reconhecimento visual de ícones" abaixo para limitações.
- Exporta o inventário catalogado para CSV, com todas as colunas acima.
- Mantém os arquivos originais intactos; não acessa memória do jogo, não automatiza gameplay e não usa credenciais/cookies.

## Limitações importantes

Esta é uma base de catalogação, não um detector confiável de itens legacy nem um reconhecedor visual de itens. Em particular:

- **O reconhecimento visual de ícones depende inteiramente do que você mesmo rotular.** Não há (e não haverá) uma biblioteca de ícones de referência baixada de terceiros — ver a seção "Reconhecimento visual de ícones" abaixo para como o catálogo é construído e suas limitações reais (recorte da screenshot, zoom/escala da UI, threshold de correspondência).
- **A duplicata visual é um heurístico grosseiro.** O hash perceptual compara a imagem inteira (incluindo o fundo escuro do inventário), então duas screenshots de abas diferentes podem ser sinalizadas como "parecidas" mesmo sendo abas distintas. Trate o sinal como "vale a pena olhar de novo", nunca como confirmação.
- **OCR de uma screenshot de aba inteira tende a não recuperar mods/tooltips** que não estejam visíveis na imagem (o tooltip do item só aparece com o mouse em cima dele). A confiança reportada ajuda a distinguir uma leitura provavelmente boa de uma provavelmente ruim, mas não substitui conferência manual.
- **Nenhum item deve ser classificado como legacy sem inspeção dos mods e comparação com fontes históricas verificáveis.** A coluna `legacy_status` existe apenas como espaço reservado no banco para uma fase futura e hoje é sempre `"not_evaluated"` — não há (e não deve haver) uma base de mods históricos inventada aqui.
- **Sem cruzamento com builds** (Magic Find, bosses, conteúdo geral). Isso precisa de uma definição de build (slots, mods desejados, prioridades) que ainda não existe no projeto; ver "Próximas etapas".

A aplicação não se conecta à conta GGG e não solicita POESESSID, senha ou tokens.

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
6. Exporte o CSV para revisão e classificação posterior. Revise especialmente as linhas com `ocr_confidence` baixo e as marcadas como possível duplicata visual.
7. Preserve os originais. O banco SQLite fica na pasta de dados do usuário, não junto às screenshots.

## Catálogo de únicos (opcional)

Formato esperado — um JSON simples `{"nome do item": "base ou null"}`, por exemplo:

```json
{
  "Headhunter": "Leather Belt",
  "Mageblood": "Heavy Belt"
}
```

Este projeto **não fornece** esse arquivo nem nenhuma lista de itens: a comparação só acontece se você mesmo criar e carregar um catálogo verificado (por exemplo, a partir do wiki oficial). Sem o arquivo, `known_unique_match` nunca é preenchido — nada é adivinhado.

## Reconhecimento visual de ícones

Como funciona, em termos simples:

1. Você importa uma screenshot de uma aba do stash (como já fazia).
2. No botão "Reconhecimento visual de ícones", seleciona essa screenshot, escolhe o layout (stash normal 12x12, quad 24x24, ou personalizado) e clica em "Detectar". A ferramenta divide a imagem em células e calcula um hash perceptual por célula.
3. Ícones que ainda não batem com nada no catálogo aparecem na lista "ainda não catalogados". Clique em um, veja o recorte ampliado, digite o nome/base/raridade e clique em "Salvar no catálogo".
4. A partir daí, qualquer célula (na mesma screenshot ou em futuras) cujo hash fique perto o suficiente do hash salvo é reconhecida automaticamente — sem precisar copiar o texto do item no jogo.

**O que isso não é:** não é um classificador que "sabe" o que é cada item por conhecimento prévio do jogo. É puramente correspondência de imagem contra o que você mesmo rotulou. Sem rótulos, nada é reconhecido.

**Requisitos para funcionar bem:**

- A screenshot precisa estar recortada rente à grade do stash (sem a barra lateral, sem o resto da janela do jogo) — esta versão não tenta localizar a grade dentro de uma captura de tela maior; um "achismo" de onde está o painel seria exatamente o tipo de suposição que este projeto evita.
- Todas as screenshots usadas precisam estar no mesmo nível de zoom/escala de UI do jogo. Um ícone do mesmo item capturado em outra escala gera um hash diferente e não vai bater — isso não é um bug a corrigir automaticamente, é como funciona um hash perceptual baseado em pixels.
- O catálogo fica salvo no mesmo banco SQLite (tabelas `icon_catalog` e `detected_icons`), então cresce com o uso: quanto mais você rotula, menos precisa rotular depois, porque os itens mais comuns (moedas, bases populares de MF, etc.) tendem a se repetir muito entre as ~50 abas.
- O limiar de correspondência (distância de Hamming ≤ 6 em 64 bits) foi escolhido por ser o mesmo já usado para duplicata visual de imagem inteira, não por ter sido validado contra screenshots reais do jogo — se você perceber falsos positivos (ícones diferentes sendo confundidos) ou falsos negativos (o mesmo ícone não sendo reconhecido), isso é esperado até ser calibrado com dados reais, e vale reportar para ajustar o valor.

## Banco de dados

- Windows: `%LOCALAPPDATA%/PoEStandardAuditor/auditor.sqlite3`
- Linux: `~/.local/share/poe-standard-auditor/auditor.sqlite3`

Bancos criados pela versão anterior (MVP 0.1 original) são migrados automaticamente na primeira abertura: as colunas novas são adicionadas sem apagar nenhum registro existente. As tabelas do reconhecimento de ícones (`icon_catalog`, `detected_icons`) são aditivas: só são criadas quando você usa essa função pela primeira vez, sem afetar bancos que nunca a usaram.

## Testes

```bash
python -m unittest discover -s tests -v
```

## Próximas etapas (mapeadas às prioridades do projeto)

1. **Reconhecimento visual de itens e únicos** — implementado via catálogo construído pelo próprio usuário (ver "Reconhecimento visual de ícones" acima), não via biblioteca de referência de terceiros — essa decisão de licenciamento/hospedagem de ícones continua não sendo necessária, porque o projeto nunca baixa nem redistribui arte do jogo. Falta: detecção automática dos limites do painel do stash dentro de uma screenshot maior (hoje exige recorte manual prévio), calibração do limiar de correspondência com screenshots reais (hoje usa o mesmo valor do hash de imagem inteira, não validado em dados reais do jogo), e agrupar a mesma raridade/borda visual como pista extra de correspondência.
2. **OCR de screenshots de stash** — OCR funciona e agora reporta confiança real, mas continua sendo OCR de imagem inteira. Próximo passo natural: permitir recortar/indicar a região do tooltip antes do OCR, em vez de rodar sobre a screenshot inteira.
3. **Detecção de duplicatas** — duplicata exata (SHA-256) e candidato a duplicata visual (hash perceptual) implementados. Falta: agrupar itens repetidos que aparecem em screenshots diferentes da mesma aba (hoje cada imagem é um registro independente).
4. **Catálogo de mods e itens legacy, com evidências históricas** — não implementado. O esquema do banco já reserva `legacy_status`, mas populá-lo exige uma fonte de dados históricos verificável, que ainda não existe no projeto.
5. **Cruzamento do inventário real com builds MF, bosses e conteúdo geral** — não implementado. Precisa de uma definição de build (formato ainda a decidir: YAML próprio, importação de Path of Building, etc.) para comparar contra os itens catalogados.
6. **Compatibilidade Windows/Linux e baixo consumo de recursos** — a importação agora roda em thread separada com barra de progresso, para não travar a interface nem acumular um lote inteiro na memória da UI em importações grandes (milhares de arquivos). A busca de duplicata visual, que antes comparava cada imagem nova contra todas as já importadas (custo quadrático), agora usa um índice em memória (BK-tree, reconstruído uma vez por chamada de importação) em vez de refazer essa varredura completa a cada imagem. Medido localmente: numa coleção "em cluster" (o caso real — muitas screenshots compartilham o mesmo fundo/UI do inventário), isso ficou em torno de 1,5–2x mais rápido que a varredura linear em lotes de alguns milhares de imagens; não é uma solução mágica (o ganho depende de quão parecidas as imagens realmente são entre si, e o custo por nó em Python ainda pesa), mas é uma melhoria real e testada para o uso real da ferramenta.

**Não há classificação automática de legacy nesta versão.** O objetivo do MVP é construir uma base de dados rastreável sem alterar os itens nem depender de acesso privado à conta.
