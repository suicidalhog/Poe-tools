# 21 | v0.44-dev — desembolso de crafting com estoque

Use a jornada do guia 20. Após Planejar craft e Conferir materiais no stash, o relatório agora acrescenta desembolso médio e máximo, custo econômico médio e valor médio de estoque consumido. Usa exatamente os preços confirmados na política; se inconsistentes, recusa. Não é uma cotação nova.

O solver agrega multiconjuntos de ações por ramo com probabilidade racional. Calcula, para cada ramo, aquisição da base + soma de quantidades faltantes vezes preço unitário; a Essence de preparação é removida do preço agregado inicial e contabilizada uma vez. Omen e orb são contabilizados separadamente. Bancada de composição desconhecida mantém custo integral. O custo máximo é o maior desembolso de um ramo possível, não a soma de máximos incompatíveis. O custo econômico continua incluindo o estoque; não se altera a política ou o orçamento original.

A distribuição adicional é limitada ao prazo do solver e 100 mil acumulações; se incompleta, o desembolso não é exibido. A base é sempre comprada pelo preço informado. O inventário é declarado, não reservado; alternativas independentes, uma tentativa, sem reinícios ou revenda. Não executa compra ou craft. Dados reais por patch, mercado, inventário autorizado, motores e gameplay continuam pendentes.

Código: craft_adaptive.py, craft_inventory.py, craft_target_ui.py. Testes: test_craft_cash.py e smoke_043_inventory_ui.py (expandido). Consulte TEST_REPORT_044.json. Sete gates preservados.
