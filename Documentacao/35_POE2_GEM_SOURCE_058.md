# 35 | v0.58-dev — requisitos base de gemas PoE 2

## Referências e escopo
Código público consultado em 13/12/2026 (branch dev, não pinado na consulta):
- https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/src/Modules/CalcTools.lua (`getGemStatRequirement`)
- https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/src/Data/Gems.lua (identificadores e proporções de atributos)
- https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/src/Data/Skills/act_int.lua (níveis da habilidade)

A implementação numérica é independente, reproduz a regra observada para gemas ativas ordinárias. Proporções de atributo não são requisitos: o cálculo usa o nível de personagem exigido pela gema, não o nível da gema. A leitura é restrita ao formato textual gerado observado, não é um interpretador Lua. Não executa arquivos nem instala PoB. Não distribuímos catálogos upstream. Confirme permissão, revisão e licença. A fórmula precisa ser conferida para a revisão selecionada; o programa não certifica que a regra permaneceu inalterada.

## Passos de integração
1. Use um checkout autorizado e confiável do PoB PoE2 correspondente ao patch da build; registre o commit completo de 40 caracteres (`git rev-parse HEAD`). Não misture arquivos de revisões diferentes. Confira que a regra de requisitos base nessa revisão corresponde ao modelo.
2. No diretório Wraeclast_Overlay execute (substitua paths, patch, commit e arquivos pelos reais):

```
python -B poe2_gem_source.py --gems /caminho/PoB/src/Data/Gems.lua --skills /caminho/PoB/src/Data/Skills/act_int.lua /caminho/PoB/src/Data/Skills/act_str.lua --patch 0_5 --revision SHA1_COMPLETO --out requisitos_poe2.json --confirm
```

No Windows use caminhos entre aspas. Selecione até 40 arquivos `act_*.lua`; o limite conjunto é 40 MiB. O patch no exemplo é ilustrativo. A saída é somente um catálogo JSON schema 4, limite 2 MiB, com hashes SHA-256 dos bytes lidos e hash canônico do conteúdo normalizado. Não sobrescreve. Os hashes não são assinatura da origem e o commit é declarado, não verificado pelo programa.
3. Em Build Intelligence > Requisitos e recursos > Importar requisitos JSON, escolha o catálogo. Também funciona em Upgrades por déficits > Importar catálogo no lote. Confirme que os requisitos base se aplicam ao cenário sem modificadores de requisitos. O programa exige game/patch e IDs exatos, nível natural explicitamente presente, qualidade zero e variante de qualidade padrão. Não utiliza nome como fallback. Preenche campos desconhecidos; conflitos interrompem a importação sem sobrescrever. Revise e confirme novamente antes de publicar.
4. Cobertura deliberadamente limitada a gemas ativas comuns com proporções explícitas válidas, Tier positivo, IDs equivalentes, sem gatilhos nem efeitos adicionais reconhecidos. Suportes, efeitos ambíguos, variantes de qualidade, níveis acima do natural e formatos não suportados não são preenchidos. Não se infere custo, reservas, compatibilidade de armas nem requisitos agregados dos suportes. A edição e avaliação de requisitos declarados continuam disponíveis.

## Testes externos
O DNS do ambiente de desenvolvimento falhou ao baixar os arquivos completos. As fontes foram verificadas por consulta ao código público, e fixtures sintéticas exercitam o parser e o cálculo, mas não comprovam compatibilidade com todo o catálogo. Se o parser rejeitar uma exportação, não force: registre o arquivo e a revisão, a mensagem de erro revisada e a estrutura mínima reproduzível autorizada. Compare amostras em vários níveis, atributos mistos, casos excluídos e valores do motor real; registre no formulário de retorno. Não envie tokens, logs privados ou catálogos sem autorização. Nenhum gate de lançamento foi alterado.
