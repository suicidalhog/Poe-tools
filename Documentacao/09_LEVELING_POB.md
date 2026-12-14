# 09 | Leveling por conjuntos PoB (v0.28)

## Uso
1. Importe uma build ou escolha uma da biblioteca da roleta e aceite para criar um perfil novo.
2. No PoB, use títulos explícitos como `Level 10`, `Lvl 20`, `Nível 30` nos conjuntos de itens, gemas e árvores correspondentes. Salve/exporte o PoB e importe a versão atualizada. Não é necessário editar o XML manualmente.
3. Em Leveling, informe o nível atual (1–100), clique Atualizar roteiro. A referência é o último nível explícito não superior ao atual; o próximo estágio é o primeiro nível superior. Árvores, gemas e equipamentos são escolhidos independentemente: seus títulos podem divergir.
4. Copiar roteiro copia o relatório. Equipamentos por estágio abre uma tabela de slots do próximo conjunto, mostra os textos originais e permite comparar referências no comparador literal mediante confirmação ou copiar o próximo item.

## Limites e critérios
- Títulos ambíguos, intervalos e duplicatas de nível não são tratados como um estágio inequívoco. Não há interpolação. Se nenhum conjunto tem nível explícito, somente o conjunto ativo resolvido é mostrado, marcado como referência sem nível. Não use o conjunto de endgame como guia de leveling por padrão.
- O nível de gema mostrado é o nível salvo no PoB, não requisito de personagem. Grupos/gemas desativados são omitidos. Itens são referências do plano, não inventário ou ofertas reais. Não se calcula compra, disponibilidade, DPS ou requisitos de atributos automaticamente. Não se escreve no PoB.
- O painel de comparação exige os dois textos para o mesmo slot e rejeita mudança de build/perfil/nível após abertura. A comparação literal não substitui PoB, e o texto do PoB pode não servir diretamente como clipboard do jogo.
- Arquivos: `leveling_loadout.py`, `leveling_loadout_ui.py`, `progress.py`, `progress_ui.py`; testes: `test_leveling_loadout.py`, `smoke_028_leveling_ui.py` (fixture sintética).
- Próxima validação: builds reais de PoE1/2, esquema de ItemSet/SkillSet por versão, requisitos de nível/atributo, disponibilidade de gemas/quests, preços reais e cálculo no motor. Nenhum gate de lançamento foi fechado.
