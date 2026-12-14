# Craft por objetivo — 0.33-dev

Objetivo do produto: partir do equipamento requerido pela build sorteada, identificar as metas obrigatórias e opcionais, buscar bases, níveis, afixos e materiais elegíveis, calcular estratégias econômicas e comparar com aquisição pronta. Referência metodológica (não código incorporado): https://www.craftofexile.com/?game=poe2 .

## Implementado
- Acesso em Build Intel, Craft e Itens / PoB. Slot ativo do PoB como referência textual; não modifica build. Resultado descartado se perfil/build ou entradas mudarem durante a execução.
- Busca textual no catálogo local de mods (até 80 ocorrências), lista IDs e intervalos. A tradução reversa parcial usa arquivo stat_translations.json fornecido; não adivinha IDs.
- Objetivos: `stat_id;mínimo inteiro positivo` (1 a 8), cada meta deve ser atendida por ao menos um afixo explícito com mínimo garantido. Alternativas de tier são aceitas; um híbrido pode atender dois objetivos. Não soma afixos, não presume probabilidade de roll.
- Busca estática por classe exata de catálogo (até 60 bases), ilvl máximo, grupos e slots; indica menor nível estrutural dos mods de uma combinação encontrada, não nível de obtenção da base. Não prova que os mods possam surgir na sequência nem simula tags dinâmicas.
- Compare até oito estados iniciais de Rare comum: `base ID;ilvl;IDs dos afixos separados por vírgula;preço de aquisição`. Informe custo das ações em uma única moeda, orçamento total e horizonte 1–4. Exalted, Annulment e Chaos substitutivo apenas PoE2. Pode preencher custos de ações pelo histórico recente; preço de base e compra pronta manuais. Escopo ordinário padrão; veja incremento 0.33 para preparação Magic e métodos especiais limitados.
- Política adaptativa maximiza chance por candidato dentro do orçamento e horizonte; empate por risco e gasto esperado. Comparação por chance e custo esperado de tentativa, fronteira de Pareto chance/gasto médio e custo médio até sucesso = (aquisição + gasto esperado)/chance, somente quando houver chance positiva. Hipótese de reinícios independentes em estados idênticos com preço constante, sem valor de revenda. Não otimiza custo global até sucesso, nem garante sucesso no orçamento após reinícios. Compara compra pronta manual, se ela atender às metas.
- Catálogo com hash e indicação de patch não confirmado; cancelamento e limites de busca. Sem ação automática no jogo.

## Próximas implementações necessárias
1. Ampliar a extração parcial de objetivos por slot com regras validadas, incluindo ranges, handlers e localização. Confirmar mínimos obrigatórios, flexíveis e rolls somados; não inferir tier pelo nome.
2. Ranking da base por DPS/APS/crítico/implicit, requisitos, preço e desempenho da build pelo motor real. Coletar ofertas autorizadas de bases limpas, magic/rare e pré-craftadas.
3. Regras por jogo/patch para Normal/Magic/Rare e operações especiais, separando efeitos determinísticos, ponderados, bloqueios e falhas: essences, omens, currencies de tiers, fraturas, bench/Elreon no PoE1 quando aplicável, fossils/Harvest/metacrafting. Não tratar bench como disponível no PoE2 por analogia. Validar regras, pesos, elegibilidade, transições e resultados por fixtures reais; desabilitar ações desconhecidas.
4. Otimizar custo esperado até sucesso, chance por orçamento, risco de perda, salvage, valor de revenda, trade e lucro; analisar cenários de preços, não prometer que maior chance implica menor custo.
5. Gerar lista de compras, receita condicional e comparação de substituições no PoB; encaminhar para leveling e Advisor sem substituir perfil automaticamente.

Exemplo do usuário: arco com +1 projétil/flecha, +2 habilidades de projétil, dano físico flat e % físico. Antes de calcular, confirmar jogo, patch, classe, existência e compatibilidade dos afixos, mínimos e dados de base. Nenhum ID, custo ou probabilidade real foi inventado para este exemplo.

Validação atual: consulte TEST_REPORT_033.json. Gates preservados. Não há certificação dos catálogos reais ou mecânicas especiais.

## Incremento 0.32 — tradução assistida e orçamento de reinícios
- No painel, use **Traduzir item PoB…** e selecione o arquivo RePoE `stat_translations.json` correspondente ao jogo/patch. Leia o relatório e clique **Aplicar metas propostas** após confirmar. A classe da base é preenchida; metas são substituídas apenas mediante confirmação. A referência precisa ser Rare com cabeçalho em inglês e contagem `Implicits: N`. O parser não mistura implícitos e explícitos.
- Regras simples com placeholders indexados, formatos `#`/`+#`, condições min/max inteiras e sem handlers. Suporta vários stats na mesma linha. Somente traduções inglesas na UI; IDs devem constar no pool ordinário estático da base/ilvl. Ambiguidades e stats repetidos não são agregados; ranges e anotações são encaminhados à revisão. Não garante cobertura, não confirma patch nem prova compatibilidade simultânea. Sem tradução importada, objetivos manuais continuam disponíveis. Referência do schema: https://lvlvllvlvllvlvl.github.io/RePoE/stat_translations.schema.html ; formato PoB: https://github.com/PathOfBuildingCommunity/PathOfBuilding/blob/dev/src/Classes/Item.lua . Nenhum código externo incorporado.
- Cálculo adicional de reinícios: para cada política calculada, usa a distribuição exata do gasto por tentativa, custo da base e orçamento total, até 10 tentativas. Só inicia uma tentativa se puder reservar o custo máximo daquela política; abandona ao sucesso ou falta de capital. Sem revenda, preços variáveis, reotimização ou reaproveitamento do item. Não é a política ótima de reinício global; é a avaliação da política existente.
- Testes com fixtures sintéticas, não com arquivo RePoE real. A UI não baixa traduções automaticamente.


## Incremento 0.33 — métodos especiais condicionais e comparação econômica
No painel Craft por objetivo PoB, somente no PoE2, marque a confirmação adicional se conferir o patch, tooltip e estado real. O modelo assume equipamento comum 3P/3S, sem corrupção, metacraft, influência, outros modificadores especiais ou capacidade extra. A confirmação não prova que as regras se aplicam. Quatro ações opcionais: Exalted/Annulment com Omen Sinistral (prefixo) ou Dextral (sufixo), um orb e um Omen por ação; apenas o lado escolhido entra no pool de adição/remoção. Sem stacking. A remoção é uniforme entre IDs removíveis elegíveis (hipótese a verificar). Os custos são somados; campos Omen representam apenas o custo do Omen. Preencher orb + Omens exige todas as cotações correspondentes (Currency e Ritual) recentes, mesma fonte/liga/moeda, com no máximo 5 min entre categorias; se faltar qualquer cotação, mantenha entrada manual. Sem confirmação, apenas ações ordinárias.

Formatos de candidato (IDs de catálogo, exemplos sintéticos; não são receitas reais):
```
B;70;a,b;1
B;70;a,b;1;a
B;70;a;1;magic;Greater Essence of Example;c;2.5
```
- 4 campos: Rare comum. 5 campos: Rare com única fratura natural existente (`a` deve ser ID presente no estado e não especial), nunca removida pelo modelo de Annulment/Chaos; nenhuma criação de fratura. Não confundir fratura física com proteção de objetivo (que encerra política após perda).
- 8 campos: Magic comum com 1–2 afixos (máx. 1P/1S), sem fratura ou craft anterior. Uma Lesser/Normal/Greater Essence, nome e ID garantido explicitamente conferidos pelo usuário para a base e patch, custo separado. O ID deve ser novo e pertencer ao pool ordinário compatível. A preparação determinística adiciona esse ID, transforma em Rare e inclui o custo da Essence na aquisição. Horizonte conta somente as ações posteriores; não há segunda Essence, Perfect Essence, mods essence-only, exceções de ilvl ou tags especiais de craft. Se o mapeamento real não couber no modelo, não usar. Não há banco de mapeamentos de Essences importado ou inferido por nome.
- Materiais esperados: contagem exata em média das ações na política selecionada, expandindo combos de orb+Omen; preparação de uma Essence aparece separadamente. Não equivale a uma lista garantida de compras. Capital máximo por tentativa é calculado separadamente. Não executa nenhuma ação no jogo.
- Comparar tetos: busca políticas sob 25/50/75/100% do orçamento total, elimina políticas idênticas e avalia até 10 tentativas de cada política com orçamento total. Mostra fronteira entre chance acumulada e gasto esperado total. Não otimiza política global de reinícios nem considera salvage, liquidez, compras de base ao vivo. Limite total 25 s, sem ranking truncado. Use Planejar craft para comparação com preço manual do item pronto.

Referências públicas de descrição das regras (consultadas 2026-12-11, não certificação de patch):
- https://poe2db.tw/us/Crafting
- https://www.poe2wiki.net/wiki/Omen_of_Sinistral_Exaltation
- https://www.poe2wiki.net/wiki/Omen_of_Dextral_Annulment
- https://www.poe2wiki.net/wiki/Omen_of_Sinistral_Annulment
- https://www.poe2wiki.net/wiki/Fracturing_Orb
- https://poe2db.tw/us/Essence

Pendências específicas: mapa autorizado Essence → base/classe → ID → patch, regra de crafted mods e suas interações, Perfect Essences, Greater/Perfect currencies, modelos de Normal/Magic mais amplos, bench/Elreon PoE1, dados de ofertas, validação real de pesos/slots e risco. Não usar referências antigas como prova de patch atual. Nenhum código externo copiado.

## 0.34 — compra pronta por coleta compartilhada
O campo de compra pronta pode receber a mediana de anúncios idênticos de um item copiado que o usuário confirma atender às metas. Exige a mesma moeda e, se custos de ações do histórico forem usados, coletas separadas por até cinco minutos. Não realiza consulta externa; preço da base e confirmação de metas ainda manuais. Ver `04_CONTRATO_OFERTAS.md`.

## 0.36: bancada terminal e anúncios de bases
Consulte `13_INTEGRACAO_E_VALIDACAO_036.md`, que contém a sintaxe e as restrições desses métodos. A busca estrutural ordinária continua separada de receitas de bancada.


## 0.41 — aquisição e materiais
Propor candidatos usa uma coleta importada, classe, metas, ilvl, orçamento e moeda. Inspeciona no máximo 40 textos avançados mais baratos de bases estruturalmente compatíveis, resolve nomes/lados de cabeçalhos únicos, descarta estados ambíguos/especiais, propõe até oito estados. Aplicar candidatos exige confirmação dos IDs e preços; a coleta e metas são revalidadas no cálculo. Não resolve rolls, tiers ambíguos, estados ocultos ou disponibilidade. A política agora apresenta máximos individuais de materiais por tentativa, incluindo orb + Omen, além da média. Máximos podem pertencer a ramos diferentes; não equivalem ao custo máximo simultâneo. Preparação de Essence e base são separadas. Consulte 18.
