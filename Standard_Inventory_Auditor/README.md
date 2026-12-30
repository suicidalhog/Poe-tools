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
- Exporta o inventário catalogado para CSV, com todas as colunas acima.
- Mantém os arquivos originais intactos; não acessa memória do jogo, não automatiza gameplay e não usa credenciais/cookies.

## Limitações importantes

Esta é uma base de catalogação, não um detector confiável de itens legacy nem um reconhecedor visual de itens. Em particular:

- **Sem reconhecimento visual de ícones.** Identificar um único pelo ícone exigiria uma biblioteca de imagens de referência dos ícones do jogo, que este projeto não baixa nem inclui — é uma decisão (fonte e licenciamento dos ícones) que ainda precisa ser tomada antes de implementar essa etapa.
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
5. Exporte o CSV para revisão e classificação posterior. Revise especialmente as linhas com `ocr_confidence` baixo e as marcadas como possível duplicata visual.
6. Preserve os originais. O banco SQLite fica na pasta de dados do usuário, não junto às screenshots.

## Catálogo de únicos (opcional)

Formato esperado — um JSON simples `{"nome do item": "base ou null"}`, por exemplo:

```json
{
  "Headhunter": "Leather Belt",
  "Mageblood": "Heavy Belt"
}
```

Este projeto **não fornece** esse arquivo nem nenhuma lista de itens: a comparação só acontece se você mesmo criar e carregar um catálogo verificado (por exemplo, a partir do wiki oficial). Sem o arquivo, `known_unique_match` nunca é preenchido — nada é adivinhado.

## Banco de dados

- Windows: `%LOCALAPPDATA%/PoEStandardAuditor/auditor.sqlite3`
- Linux: `~/.local/share/poe-standard-auditor/auditor.sqlite3`

Bancos criados pela versão anterior (MVP 0.1 original) são migrados automaticamente na primeira abertura: as colunas novas são adicionadas sem apagar nenhum registro existente.

## Testes

```bash
python -m unittest discover -s tests -v
```

## Próximas etapas (mapeadas às prioridades do projeto)

1. **Reconhecimento visual de itens e únicos** — ainda não implementado. Precisa de uma decisão sobre a fonte dos ícones de referência (licenciamento/hospedagem) antes de qualquer correspondência de imagem item a item. O hash perceptual desta versão é só uma pista grosseira de "imagem parecida", não reconhecimento de item.
2. **OCR de screenshots de stash** — OCR funciona e agora reporta confiança real, mas continua sendo OCR de imagem inteira. Próximo passo natural: permitir recortar/indicar a região do tooltip antes do OCR, em vez de rodar sobre a screenshot inteira.
3. **Detecção de duplicatas** — duplicata exata (SHA-256) e candidato a duplicata visual (hash perceptual) implementados. Falta: agrupar itens repetidos que aparecem em screenshots diferentes da mesma aba (hoje cada imagem é um registro independente).
4. **Catálogo de mods e itens legacy, com evidências históricas** — não implementado. O esquema do banco já reserva `legacy_status`, mas populá-lo exige uma fonte de dados históricos verificável, que ainda não existe no projeto.
5. **Cruzamento do inventário real com builds MF, bosses e conteúdo geral** — não implementado. Precisa de uma definição de build (formato ainda a decidir: YAML próprio, importação de Path of Building, etc.) para comparar contra os itens catalogados.
6. **Compatibilidade Windows/Linux e baixo consumo de recursos** — a importação agora roda em thread separada com barra de progresso, para não travar a interface nem acumular um lote inteiro na memória da UI em importações grandes (milhares de arquivos). A busca de duplicata visual, que antes comparava cada imagem nova contra todas as já importadas (custo quadrático), agora usa um índice em memória (BK-tree, reconstruído uma vez por chamada de importação) em vez de refazer essa varredura completa a cada imagem. Medido localmente: numa coleção "em cluster" (o caso real — muitas screenshots compartilham o mesmo fundo/UI do inventário), isso ficou em torno de 1,5–2x mais rápido que a varredura linear em lotes de alguns milhares de imagens; não é uma solução mágica (o ganho depende de quão parecidas as imagens realmente são entre si, e o custo por nó em Python ainda pesa), mas é uma melhoria real e testada para o uso real da ferramenta.

**Não há classificação automática de legacy nesta versão.** O objetivo do MVP é construir uma base de dados rastreável sem alterar os itens nem depender de acesso privado à conta.
