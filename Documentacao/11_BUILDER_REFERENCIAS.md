# Builder: reserva, sockets e crafting — v0.30-dev

## Referências consultadas (11/12/2026)
- Path of Crafting: https://pathofcrafting.net/ — página informa pausa; referência histórica de planejamento PoE2. Não é uma dependência disponível.
- Craft of Exile: https://www.craftofexile.com/?game=poe2 — calculador, simulador, emulador e regras para comparação. Sem integração API/licença de reutilização confirmada; link explícito apenas.
- Vorici: https://siveran.github.io/calc.html e https://github.com/Siveran/siveran.github.io — calculador comunitário de cores PoE1. Código/licença e constantes de patch não confirmados; nenhum código externo incorporado.
- Mana/Auras: https://poe.mikelat.com/ — referência histórica, não presumir atualização.
- Reserva PoE1: https://www.poewiki.net/wiki/Reservation ; reserva PoE2: https://www.poe2wiki.net/wiki/Reservation ; Spirit: https://www.poe2wiki.net/wiki/Spirit .
- PoB: https://github.com/PathOfBuildingCommunity/PathOfBuilding — motor de cálculo de referência.

## Implementado
Aba Build Intel → Mana / Spirit / Sockets. Mostra classe, ascendência, hash e recursos salvos no PoB ativo, inclusive após roleta. Não usa os recursos salvos como valores finais sem confirmação; o JSON inicial é fictício. Se mudar perfil ou PoB, cálculo é recusado até reabrir painel.

Reserva: por recurso e conjunto de armas, capacidade total, mínimo livre e até 16 habilidades com custo final inteiro, prioridade e obrigatoriedade. Busca exaustiva maximiza soma de prioridades fornecidas, desempata pelo menor custo; se obrigatórias não couberem, retorna inviável. Não certifica compatibilidade de gemas, buffs ou custos. Para PoE1 Mana/Life, para PoE2 Spirit/Mana/Life. A função auxiliar `simplified_reservation` calcula (base × multiplicador + adicional)/(1+eficiência/100) sem arredondamento; não é simulador completo de stacking/rounding. Não está exposta como regra oficial na UI.

RGB: somente PoE1; até seis sockets, três probabilidades independentes somando 1, contagens desejadas exatas, métodos com cores garantidas e custo por tentativa na mesma unidade. Modelo multinomial condicional; compara custo médio e tentativas para probabilidade acumulada aproximada de 90%. Não modela branco, alteração de número de sockets, links, correlação, distribuição real de atributos, nem receitas reais. Não aplicar ao PoE2. Custos de métodos e probabilidades precisam ser fornecidos e verificados.

## Próximo desenvolvimento
1. Contrato PoB/PoE2Brain para reservas finais, mana livre, Spirit por conjunto e custos de habilidade; fixtures reais e seleção do conjunto ativo. Restrições na roleta/gerador somente quando os dados forem completos.
2. Catálogos versionados de auras, suportes, requisitos, regras de reserva e arredondamento; conferir contra motor e jogo. Otimizar auras com DPS/EHP efetivos, nunca inferidos da prioridade manual.
3. Modelo real de cores PoE1: obter fonte e licença verificáveis, verificar fórmula comunitária, receitas, sockets brancos, custos, alternativas e patch. Comparar com Vorici; não copiar código sem licença. PoE2: tratar sockets de runas e suportes separadamente; jamais herdar modelo RGB.
4. Craft of Exile/Path of Crafting como referências de UX e validação de cenários de crafting, não scraping ou dependência de serviços. Conferir os resultados com catálogo licenciado e dados reais de mercado.
5. Integração futura com custo de equipamento, leveling e Advisor; registrar origem, patch e qualidade. Não alterar RELEASE_GATES para dar aprovação a testes sintéticos.
