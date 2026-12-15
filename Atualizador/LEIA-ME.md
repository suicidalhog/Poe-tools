# Atualizador consolidado 0.72-dev (opcional)
Para instalação nova, use o código completo da pasta `Wraeclast_Overlay`. Não é necessário aplicar patch. Este atualizador é somente para instalações conhecidas de 0.7.3 até 0.71-dev, ou reinstalação de 0.72-dev. Feche overlay e editores/agentes. Faça backup do código e dos perfis antes de aplicar. O payload é a pasta irmã `Wraeclast_Overlay`; não separe as pastas. O manifesto mantém os hashes e estados anteriores originais para os arquivos de execução/testes incluídos; documentos históricos não são instalados/removidos. Arquivos locais divergentes são recusados. Não force.

Windows (PowerShell, nesta pasta):
```powershell
$project = 'C:\caminho\Wraeclast_Overlay'
python aplicar_patch_071.py "$project"
if ($LASTEXITCODE -ne 0) { throw 'Incompatibilidade; nada alterado.' }
python aplicar_patch_071.py "$project" --apply
if ($LASTEXITCODE -ne 0) { throw 'Falha na atualização; revise o erro.' }
```
Linux (nesta pasta):
```sh
python3 aplicar_patch_071.py /caminho/Wraeclast_Overlay && python3 aplicar_patch_071.py /caminho/Wraeclast_Overlay --apply
```
O script executa testes antes/depois, cria backup de arquivos alterados e reverte mudanças em caso de falha. Não altera perfis ou cache. Esperado após atualização: consultar CI da revisão (nome do script mantido para compatibilidade). A documentação atual fica na raiz e em `Documentacao/` do ZIP, não no projeto antigo. Se precisar mesclar alterações locais, faça revisão de diff em branch separada.
