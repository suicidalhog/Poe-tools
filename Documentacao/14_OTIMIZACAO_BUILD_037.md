# 14 | Otimização de builds por árvore e orçamento (0.37-dev)

No painel **Build Intel → Variantes PoB**, o gerador agora combina três dimensões: ItemSets, SkillSets e Specs existentes. O limite de 12 combinações antes de excluir a original permanece. Apenas árvores do mesmo patch e com metadados de classe/ascendência iguais aos da árvore ativa aparecem. IDs de árvore são posições 1-based, não identificadores ItemSet; posições conflitantes com IDs explícitos são recusadas. Árvores sem metadados não são certificadas como compatíveis. O usuário deve revisar a árvore, pontos, requisitos, skill principal e cenário. O gerador não cria nós nem determina conectividade ou viabilidade da árvore. Não altera a build original e remove métricas salvas nas variantes. O registro de origem experimental inclui `tree_spec`.

Após **Avaliar lote CLI** terminar integralmente, **Otimizar orçamento** pede moeda única, orçamento total e custo total estimado de cada candidato. A fronteira de Pareto considera menor custo, maior DPS e maior EHP; exclui candidatos acima do orçamento. Custos desconhecidos não viram zero. Custo zero explicitamente informado significa cenário sem custo, não preço verificado. Não mistura resultados de lotes diferentes. O ranking não persiste após fechar o painel, regenerar variantes ou iniciar outro lote. Resultados do motor continuam sem certificação semântica. O lote também recusa níveis diferentes ou contexto ausente antes de chamar a CLI. Não usa preços automáticos, nem produz uma estimativa integral dos custos de árvores, gemas e equipamentos.

Testes novos cobrem combinações, árvores isoladas, patch e classe divergentes, limite, origem, níveis, orçamento, dados ausentes e lote incompleto. Teste gráfico usa CLI simulada. A bateria integral foi interrompida pelo limite de execução do ambiente, então seis smokes direcionados foram executados separadamente. Relatórios 036 são históricos, não evidência de regressão integral 037. Os sete gates permanecem abertos.

## Próximas tarefas ainda independentes
- Geração de candidatos a partir de catálogo com validação estrutural e requisitos; criação de equipamentos/gemas/árvores do zero não implementada.
- Custos automáticos por variante a partir de referências autorizadas e comparáveis; validação de recálculo real e aplicação de melhorias a uma cópia do PoB.
- Crafting especial e validação de pools, rolls, receitas e ofertas por objetivos; assistentes específicos de mecânicas e integração de orçamento.
- Web/Desktop, integração Linux e testes de stress/empacotamento.

Consulte 13, 02 e RELEASE_GATES.json para os bloqueios externos; não há evidência de liberação 1.0.
