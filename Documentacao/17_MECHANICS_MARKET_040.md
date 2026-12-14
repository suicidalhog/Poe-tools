# 17 | Recompensas + mercado (0.40-dev)

O painel `Recursos + mercado` (Atlas) e o botão `Recompensas` (overlay compacto) conectam `resource_planner.py` a `market_quotes.material_basket` por meio de `mechanics_market.py`. O usuário fornece custos **exibidos** e recompensas imediatas de até 16 opções, com até 6 recursos incluindo a unidade monetária. As recompensas de exchange suportadas são precificadas uma única vez por cálculo. O histórico deve ter fonte, liga, moeda e coletas coerentes; a ausência de qualquer cotação impede o cálculo, inclusive para uma opção não selecionada. Não há rede nova, acesso à conta, cliques ou ações no jogo.

Exemplo sintático (não preços, recompensas ou regras reais):

```json
{"unit":"Chaos","capacities":{"Tribute":1000,"Chaos":5},"options":[{"name":"Compra A","group":"A","costs":{"Tribute":700,"Chaos":1},"materials":[{"category":"Currency","name":"Exalted Orb","quantity":3}]},{"name":"Adiar B","group":"B","kind":"reserve","required":true,"costs":{"Tribute":200}}]}
```

`group` é uma exclusão mútua explícita; a reserva é obrigatória e apenas não monetária, sem materiais recebidos. `required:true` em compras permite registrar uma escolha obrigatória. O algoritmo maximiza o valor bruto das recompensas adquiridas menos taxas monetárias sob todos os limites; custos em Tribute ou artefatos não são convertidos em moeda. `unit` precisa coincidir com a unidade de referência do histórico. Cada compra só pode ser adquirida uma vez, e custos e recompensas devem ser independentes além das exclusões fornecidas. Reservas somente não precisam de cotação. Para Expedition, informar separadamente os recursos por tipo de artefato, sem presumir equivalências. Não se modelam descontos, rerolls, retorno futuro ou disponibilidade. O relatório é uma fotografia da análise (timestamps UTC); recalcule antes de agir. Copiar cálculo atualizado exige novo cálculo e respeita o perfil ativo. As cotações não são vendas efetivadas.

O overlay ganhou atalhos para Advisor e Mapas em lote. Corrigida a omissão das regras personalizadas do Map Inspector no relatório do Advisor. Sem alteração dos critérios ou inferência de segurança.

Testes sintéticos: otimização multidimensional, exclusão, reserva, cotação expirada, unidade e fonte incompatíveis, aliases, falta de preço, resultado negativo, confirmação e escopo gráfico. A validação real das mecânicas por patch, preços e gameplay permanece aberta. O modo HTML continua somente leitura; sem injeção no jogo. Os sete gates não foram alterados.
