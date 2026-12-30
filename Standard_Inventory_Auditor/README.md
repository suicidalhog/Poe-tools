# PoE Standard Inventory Auditor — MVP

Ferramenta local e offline-first para catalogar screenshots de stash e textos de itens do Path of Exile 1 Standard.

## O que esta versão faz

- Importa imagens em lote: PNG, JPG/JPEG, WEBP, BMP e TIFF.
- Calcula SHA-256 para identificar arquivos repetidos.
- Registra imagens e textos em SQLite local.
- Importa arquivos TXT com texto de item copiado do jogo (Ctrl+C).
- Extrai campos preliminares: raridade, nome e base quando identificáveis.
- OCR opcional usando Tesseract + Pillow + pytesseract.
- Exporta o inventário catalogado para CSV.
- Mantém os arquivos originais intactos; não acessa memória do jogo, não automatiza gameplay e não usa credenciais/cookies.

## Limitações importantes

Esta é uma base de catalogação, não um detector confiável de itens legacy. OCR de screenshots de abas inteiras pode não recuperar mods ou tooltips que não estejam visíveis. Nenhum item deve ser classificado como legacy sem inspeção dos mods e comparação com fontes históricas verificáveis.

A aplicação não se conecta à conta GGG e não solicita POESESSID, senha ou tokens.

## Requisitos

- Python 3.10 ou superior.
- Tkinter (normalmente incluído na instalação do Python).
- Para OCR: Tesseract instalado no sistema e dependências opcionais:

```bash
python -m pip install -r requirements-ocr.txt
```

No Windows, instale o Tesseract separadamente e, se necessário, configure o executável no PATH. Sem OCR, a importação de imagens e a importação de TXT continuam funcionando.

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

1. Faça cópias das screenshots para uma pasta de trabalho.
2. Importe as imagens em lote.
3. Importe os textos de itens copiados do jogo em arquivos .txt.
4. Exporte o CSV para revisão e classificação posterior.
5. Preserve os originais. O banco SQLite fica na pasta de dados do usuário, não junto às screenshots.

## Banco de dados

- Windows: `%LOCALAPPDATA%/PoEStandardAuditor/auditor.sqlite3`
- Linux: `~/.local/share/poe-standard-auditor/auditor.sqlite3`

## Testes

```bash
python -m unittest discover -s tests -v
```

## Próximas etapas

- Melhorar reconhecimento de nomes de únicos com catálogo versionado.
- Agrupar screenshots por stash tab e detectar duplicatas visuais.
- Criar revisão assistida de OCR e associação item/base/modificadores.
- Implementar comparação de mods históricos com evidências e grau de confiança.
- Criar camada Build Intelligence para cruzar itens reais com builds.

**Não há classificação automática de legacy nesta versão.** O objetivo do MVP é construir uma base de dados rastreável sem alterar os itens nem depender de acesso privado à conta.
