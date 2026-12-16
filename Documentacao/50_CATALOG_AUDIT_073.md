# 50 — Auditoria de compatibilidade de catálogos (0.73-dev)

## Problema e decisão

A consulta pública da 0.72 recebeu bases, afixos e árvores nos dois jogos, mas o cenário PoE2 não validou a flag de essência. O esquema publicado pelo fornecedor [RePoE](https://github.com/repoe-fork/repoe/blob/master/RePoE/schema/mods.json) declara `is_essence_only` como booleano obrigatório. Essa declaração não demonstra que o exportador PoE2 define o campo como falso quando ausente. Por isso a implementação não atribui valor padrão nem deduz a flag pelo nome do afixo. A API estrita continua recusando odds se houver candidato de peso positivo e flag desconhecida/afixo inválido.

## Desktop

Em Craft Pool, informe base/ID, ilvl, IDs atuais (se aplicável), e lado. Clique **Auditar catálogo**. É uma simulação de compatibilidade do estado informado, não uma identificação confirmada de item. Não usa o filtro visual de nível, porque este não altera o denominador. A auditoria usa o mesmo cache local do motor, não faz HTTP, não escreve dados, não calcula chance e não modifica o item. Utiliza um worker compartilhado e descarta resultados cancelados ou fora do contexto. O resultado JSON informa hashes de origem, uma amostra de IDs e o status. O painel de cálculo permanece separado.

## CLI

Na pasta Wraeclast_Overlay, use o cache já sincronizado pelo Data Hub:

```sh
python -B diagnostico_crafting.py --game "PoE 2" --audit-matrix
python -B diagnostico_crafting.py --game "PoE 1" --audit-matrix --ilvl 80
python -B diagnostico_crafting.py --game "PoE 2" --audit --base "ID EXATO" --ilvl 80
```

`--cache` permite apontar para um cache local; `--sync` é opcional e explícito. `--audit` aceita `--existing` repetido e `--side`. A matriz seleciona deterministicamente até 24 classes distintas por nome exato na origem, uma base comum, liberada e sem implicits por classe; não pressupõe diversidade suficiente de tags. Não aceita `--target`. O limite é para tempo e tamanho do relatório, não para o número de candidatos analisados em cada cenário.

## Como interpretar

- `ordinary_pool_compatible`: o modelo ordinário processou o estado sem ambiguidade detectada e encontrou resultados positivos; não prova a mecânica ou patch do jogo.
- `blocked`: existe flag desconhecida em candidato de peso positivo ou entrada inválida; odds e custos esperados não são emitidos.
- `blocked_state`: a base, o estado ou seus campos impedem a análise.
- `empty`: nenhum resultado conhecido de peso positivo; não há chance calculável.
- `known_weight` é a soma **apenas** dos resultados conhecidos; quando bloqueado não é denominador completo.
- O perfil de flags abrange todos os mods, incluindo os fora do domínio ordinário. A contagem de bloqueios considera somente candidatos positivos, salvo entradas malformadas que impedem confirmar elegibilidade.
- Os relatórios têm amostras limitadas com indicação de truncamento, mas as contagens por cenário percorrem todos os mods. Cancelamento invalida o resultado parcial.

## CI

Public catalog probe gera `poe1_audit.json` e `poe2_audit.json` do mesmo cache previamente consultado, sem requisições extras. O sucesso da tarefa confirma que gerou o diagnóstico, não certifica catálogo/patch. O smoke 073 verifica na UI real (Tk, fixture) a recusa estrita de cálculo e a auditoria assíncrona separada.

Próximo trabalho: qualificar a fonte real e seu formato por jogo/patch, validar a semântica da flag no exportador PoE2, comparar pesos e resultados contra motor real; somente então aceitar adaptador específico por origem e versão. O gate catalog_real permanece bloqueado.
