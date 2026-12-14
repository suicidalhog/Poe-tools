# 04 | Contrato de ofertas — v1 (estado 0.34)
O avaliador consome snapshots de uma fonte autorizada. O serviço que consulta o mercado real ainda precisa ser implementado. Desde 0.41 há um provedor de referência sobre exportação estática autorizada; consulte 18 para execução e limites. A ponte local e o importador JSON já existem (`offer_bridge.py`, `market_comparables.py`, `offer_session.py`). Não use cookies/tokens de terceiros, endpoints privados ou scraping proibido. A declaração de origem não prova autenticidade nem autorização.

## Snapshot JSON
Exemplo estrutural vazio; não contém cotações reais:
```json
{"schema_version":1,"game":"PoE 2","league":"NOME REAL DA LIGA","source":"NOME DA FONTE AUTORIZADA","unit":"Divine","observed_at":0,"price_type":"asking","complete_item_text":true,"offers":[]}
```
Substituir `observed_at` por timestamp Unix em segundos da coleta; zero é inválido. Snapshot recente: PoE1 menos de 15 min, PoE2 menos de 60 min (política local, não garantia de disponibilidade). Cada oferta: `id` (único, não pessoal), `item_text` (texto completo em modo avançado com raridade/base/ilvl e detalhes), `unit` (igual ao snapshot), `price` (positivo por unidade), `quantity` (inteiro 1), `available` (true se disponível na coleta). Máximo 2.000 ofertas e 16 MiB. Não incluir vendedor, mensagens ou credenciais. Importação exige confirmação de origem/completude.

## Transporte HTTP local
Serviço separado, escutando exclusivamente em `127.0.0.1` (porta configurável, padrão 8767). `POST /v1/offers/search`, `Content-Type: application/json`:
```json
{"schema_version":1,"request_id":"identificador gerado pelo cliente","game":"PoE 2","league":"LIGA REAL","item_text":"TEXTO COMPLETO DO ITEM"}
```
HTTP 200: snapshot acima mais `request_id` idêntico. Sem resultados: `offers: []` e restantes campos válidos. HTTP 429: `Retry-After` em segundos ou data HTTP. Outros erros: não-200. Sem redirects, compressão, proxy ou retry automático pelo cliente. O serviço deve obter ofertas reais sem reconstruir textos como se fossem completos; não registrar texto de itens ou credenciais. O operador responde pela autorização, privacidade e limites externos.

Cliente: uma consulta simultânea por processo, intervalo mínimo 10 s, pausa persistente em disco e memória de no mínimo 60 s após 429 (ou Retry-After maior), socket timeout 8 s, prazo verificado entre leituras. Cancelar descarta o resultado; leitura bloqueada aguarda timeout. Não é limite absoluto contra serviço malicioso que envia cabeçalhos lentamente: use somente servidor confiável. Offline desabilita ponte; importação manual permanece. Texto do item/jogo/liga enviados apenas após confirmação explícita, não ao copiar automaticamente; não envia perfis, tokens, personagens ou histórico.

## Validação e consumo
- Nomes gerados dos raros são ignorados na comparação literal; ordem, idioma, rolls e estados precisam coincidir. Não prova equivalência oculta. Mediana/quartis empíricos com pelo menos cinco ofertas exatas; não implica vendedores independentes. Preço anunciado não equivale a venda.
- Comparação próxima no painel dedicado opt-in; no Price Check compacto aparece separadamente quando a amostra exata é insuficiente: somente linhas simples reconhecidas em inglês, tolerância relativa por linha, demais linhas/ordem iguais. Análise descritiva separada, não preço exato do alvo.
- Sessão mantém até oito coletas explicitamente solicitadas, isoladas por perfil/jogo/liga/item; rejeita expiradas. Aquisição + materiais: ofertas exatas suficientes da base e alvo, mesma origem, liga, unidade e janela de cinco minutos, materiais recentes compatíveis no histórico. Quantidades manuais; calcula uma tentativa, não receita integral. Upgrade pode reutilizar ofertas da sessão com métricas salvas.
- UI: Smart Loot + preços → Comparáveis JSON → Provedor local de ofertas; salvar referência na fila. Fluxos de aquisição e upgrades podem reutilizar ofertas consultadas. Ainda não há pesquisa de mercado ao vivo automática ao copiar item.
- Fixtures: `test_offer_bridge.py`, `test_offer_session.py`, `smoke_offer_018_ui.py`, `smoke_session_019_ui.py`. Simulam HTTP local; não certificam mercado real.

## 0.34 — uma coleta compartilhada entre módulos
- Smart Loot + preços → Importar coleta de ofertas: confirmação explícita, validação integral do JSON, até quatro coletas (uma por perfil/jogo/liga), somente memória. Importar coleta mais antiga é recusado; falha não substitui a anterior. Remover coleta importada não apaga consultas individuais existentes.
- Loot Inspector (inclusive atalho de leitura do clipboard) e Smart Loot: avaliação local automática por texto completo com ilvl, usando coleta recente mais nova entre a consulta individual e a importada. Empate favorece consulta individual. Não mescla amostras e não recorre a uma coleta mais antiga só porque a nova tem poucos anúncios. Cinco anúncios exatos mínimos; sem correspondência ou texto incompleto: desconhecido. O arquivo de origem não é monitorado.
- Comparações de aquisição + materiais e upgrades podem reutilizar coleta importada pelo modo de sessão já existente. Stash usa somente a coleta importada do perfil, não consultas individuais. A soma de medianas de anúncios de equipamentos fica separada dos subtotais de exchange, sem inferir patrimônio líquido, liquidez ou preço de venda.
- Craft por objetivo PoB: defina metas e moeda, copie um item completo do jogo que atenda às metas e clique em Preço pronto do item copiado. Confirme atendimento das metas; não presumimos que o PoB contém texto de trade completo nem inferimos equivalência. O campo é preenchido com mediana exata; revalida escopo, coleta, moeda, metas e validade no início do cálculo. Se os custos de ação vierem do histórico, exige intervalo de até cinco minutos entre coleta de anúncios e materiais; custos manuais não ganham proveniência automática. Editar o campo torna-o novamente um preço manual. A comparação de tetos não usa esse preço no ranking. Nenhuma oferta é comprada ou vendida.
- Testes: `test_offer_collection_034.py`, `smoke_034_collection_ui.py`. Fixtures sintéticas; não certificam coleta real. A aquisição de bases no solver permanece manual; esta entrega não implementa reconhecimento de todos os afixos nem coleta ao vivo.
