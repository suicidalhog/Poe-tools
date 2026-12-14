# 13 | Integração consolidada 0.36-dev e próximos passos

Esta edição reúne os novos incrementos do núcleo; não é 1.0, nem prova de conclusão de todo o roadmap. Os sete requisitos de `RELEASE_GATES.json` permanecem sem evidência real. Para critérios de aceitação, use o arquivo de gates e a tabela de responsáveis do documento 02. Para instalação e coleta, use 03. Nenhuma mudança visual ampla foi feita.

## O que foi acrescentado

| Fluxo / entrada | Implementação e limites |
|---|---|
| Build Intel → Variantes PoB → Avaliar lote CLI | Até 12 candidatos, sequenciais; descoberta e sondagem da CLI configurada; somente métricas positivas DPS/EHP reconhecidas, hash/fingerprint, classe/ascendência, patch e configuração coerentes. Limites de 90 s por subprocesso e 240 s no lote; cancelamento e limpeza dos temporários durante encerramento normal. Não altera o PoB ativo, não aceita lote incompleto para Pareto. Motor real não instalado/testado; possível persistência de processos filhos ou cache do motor. Não valida a semântica de um JSON plausível. Não executa comandos arbitrários de feeds. |
| Craft por objetivo → Bases em ofertas | Consulta coleta local autorizada e recente, filtrando Rare comum por nomes de bases e ilvl estrutural. Até 30 referências de textos distintos; não é uma pesquisa ao vivo, nem preço de venda ou garantia de estado/rolls. Confirme disponibilidade, IDs de afixos e preço antes de preencher o candidato. Não automatiza compra. |
| Craft por objetivo → bancada terminal PoE1 | Candidato `base;ilvl;IDs;preço;bench;ID_crafted;preço_da_receita`. Confirme receita desbloqueada, patch e classe, Rare sem craft prévio e sem metamods. O solver permite uma única adição final se concluir todas as metas com mínimo garantido, slot/grupo compatível e orçamento. Não cria multimod, não remove craft, não simula rolls, nem presume custos ou requisitos reais da bancada. A busca estrutural de bases ordinárias não inclui metas exclusivamente de bancada; informe a base candidata explicitamente. Os consumos indicam receita, não os componentes reais. |
| Atlas → Planejar recursos | Otimizador exato para até 16 opções e seis recursos, grupos exclusivos e itens obrigatórios; permite reservar recursos para uma decisão futura sem contabilizar a reserva como lucro. Usa custos e benefícios líquidos informados e observados; não modela automaticamente reroll, adiamento ou probabilidades de recompensas de Ritual/Expedition. |
| Unified Advisor | Inclui próximo estágio explícito do PoB e referências de anúncios textualmente idênticos quando há coleta compatível. Não representa inventário atual ou custo agregado de progressão. |
| Build Intel → Exportar resumo Web | JSON somente leitura, importável no Build Lab do HTML. Inclui jogo, liga, classe, nível, patch, métricas salvas, nomes de equipamentos e gemas. Não contém nome de perfil/personagem, XML integral, tokens ou caminhos locais; revise os nomes antes de compartilhar. Não é sincronização em rede, importação de build executável ou recálculo. |
| Parser de árvore | `activeSpec` interpretado como posição 1-based; seleção ambígua/malformada não é adivinhada. Verificar fixture real PoE2. |
| CI offline | Workflow de teste de núcleo para Windows/Linux e Python 3.11/3.13; não executado em serviço externo nesta edição. Sem upload de perfis, sem segredos e sem publicação automática. |

O catálogo, os preços e os motores simulados usados nos testes não são dados reais. Referências para conferência de regras: https://www.poewiki.net/wiki/Crafting_Bench ; https://github.com/PathOfBuildingCommunity/PathOfBuilding (src/Classes/TreeTab.lua). Para PoE2, confirmar o formato com a versão real utilizada.

## O que exige amigos/ambiente externo agora

1. Windows: rodar testes e smokes reais, instalação e atualização; repetir com PoE1/2 abertos, comparar FPS/frametime, CPU/RAM, atalhos e HUD. Linux: repetir em X11 e Wayland/XWayland, Steam Proton e drivers reais.
2. Motores: instalar e configurar CLIs confiáveis, confirmar flags e JSON, executar DPS/EHP e lote com PoBs conhecidos, comparar com GUI no mesmo cenário; validar cancelamento, isolamento e seleção de árvore.
3. Mercado: confirmar fonte autorizada, duas sincronizações por jogo/liga, identificar categorias e moedas; conectar provedor de ofertas e validar item real EN/PT, comparáveis, atualização e rate limit. Não usar endpoints privados.
4. Catálogos: coletar versões autorizadas, validar pesos, traduções, tiers, tags, slots, estados e custos de métodos especiais com exemplos reproduzíveis. Conferir especificamente bancada, Omens, Essences e fraturas.
5. Enviar relatórios sanitizados conforme 03 e 06, sem perfis, cookies, tokens, logs brutos ou itens privados. Validar cada gate com evidências e revisão humana.

## Trabalho de código que continua pendente (não depende exclusivamente de PC)

- Gerador completo de builds do zero e otimização de passivas/gemas/equipamentos (o lote atual avalia variantes existentes); meta ao vivo por fonte permitida.
- Solver de crafting especial completo e seleção probabilística/econômica global de bases, catálogo de receitas e integração automática de compra pronta com metas; preços dependem de dados reais.
- Parser universal de raros, normalização de afixos/rolls/tier e valorização de comparáveis aproximados com confiança; coletor autorizado real, atualização automatizada e persistência adequada.
- Regras verificadas de Ritual, Expedition, Sekhemas, Atlas e demais mecânicas, integração de progressão e orçamento mais profunda; coleta de stash autorizada e filtros certificados.
- Atalhos globais Linux, HUD em compositores reais, backend web compartilhado e seguro, empacotamento nativo/CI executada; testes de stress, licenças e revisão visual final.

Algumas dessas partes podem ser desenvolvidas antes dos testes externos; a validação final e as decisões sobre regras, permissões, layout e licença não podem ser substituídas por fixtures. Não apresentar este kit como pronto para release.
