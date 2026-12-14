# 20 | v0.43-dev — materiais de crafting x stash

## Uso
1. Importe ou sorteie PoB; abra Build Intelligence → Craft por objetivo. Confirme metas, catálogos, candidatos, preços e hipóteses; execute **Planejar craft** (não Comparar tetos).
2. Clique **Conferir materiais no stash…** e escolha um JSON autorizado no formato v1 do guia 08. Confirme origem, categorias, quantidades atuais e disponibilidade.
3. O relatório original é preservado e ganha a cobertura de cada alternativa, usando o máximo individual de consumo por tentativa, incluindo uma Essence de preparação quando aplicável. Nomes e categorias devem coincidir exatamente. Ausência no arquivo significa zero declarado, não zero no jogo. Receitas de bancada de custo agregado não possuem composição identificada; aparecem como desconhecidas.
4. Cada alternativa é analisada independentemente. Não há reserva, débito, leitura da conta, estimativa de aquisição de bases ou cálculo de estoque para reinícios. Máximos individuais podem vir de ramos distintos; não somar como um único ramo. Nenhum preço é alterado: custo econômico inclui materiais possuídos. A confirmação não comprova que a exportação está atualizada. O resultado é uma fotografia do cenário, não uma lista de compras garantida.
5. Mudança de perfil/build, metas, custos, orçamento, coleta ou validade exige recálculo antes de reaplicar o inventário. A análise permanece em memória, não grava o stash no perfil nem realiza ações de jogo.

## Arquivos
`craft_inventory.py`, `craft_target_ui.py`, `test_craft_inventory.py`, `smoke_043_inventory_ui.py`. O coletor inclui o novo smoke e identifica 0.43-dev. Os sete gates não foram alterados.

## Validação externa restante
Repetir em PoE1 e PoE2 com exportação legítima e nomes/categorias reais. Conferir Essences, Omens, orbs e eventual composição da bancada; validar o inventário antes de cada tentativa. Implementar aquisição autorizada, dados reais e cálculo de materiais de reinícios em ciclo posterior. Não houve mercado ao vivo, motor externo ou gameplay nesta entrega. Consulte o relatório 043 para os testes efetivamente executados e o documento 18 para o restante do desenvolvimento.
