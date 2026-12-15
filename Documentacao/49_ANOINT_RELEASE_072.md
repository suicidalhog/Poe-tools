# 0.72-dev — Anoint/Instill e pacote automatizado

Crafting → Anoint / Instill. Informe jogo (perfil), patch, catálogo JSON autorizado e confirme a origem. Exemplo sintético, NÃO usar no jogo:

    {"schema":1,"game":"PoE 2","patch":"test","source":"fixture synthetic","recipes":[{"notable":"Example","ingredients":["A","B","A"]}]}

Use nomes exatos de mercado e três ingredientes para receita de amuleto. PoE1 Oil; PoE2 Delirium. Preserva ordem declarada no PoE2 e agrega materiais repetidos para o custo. Não modela corrupção, elegibilidade, upgrades de emoções, substituição, efeitos ou sinergias. Preço ausente/desatualizado é desconhecido. Sem automação de gameplay. Referências de consulta: https://www.poewiki.net/wiki/List_of_passive_skill_anointments e https://www.poe2wiki.net/wiki/Liquid_emotion. Nenhum catálogo foi copiado dessas páginas; conteúdo real e nomes da fonte ainda precisam validação.

Na raiz: python -B EMPACOTAR_DESKTOP.py --out release-package
ZIP somente dos arquivos do manifesto, hashes e suíte/backend da cópia extraída com perfil isolado. BUILD_REPORT.json registra tamanho, hash, arquivos e gates. Workflow Verified desktop package executa em Windows/Linux, publica artefatos somente após sucesso. Não inclui arquivos privados locais nem promove 1.0. Android inalterado.

Consulta de catálogos públicos em CI separado (Public catalog probe): executa o diagnóstico existente uma vez, sem conta, tokens ou preços. O relatório distingue resposta obtida e falha; o job bem-sucedido indica somente conclusão do diagnóstico, não validade do patch ou aprovação dos gates.

Evidência da consulta 15/12/2026: seis catálogos públicos obtidos (PoE1: 5670 bases, 41336 mods, 3462 nós; PoE2: 5921 bases, 18697 mods, 5593 nós). O cenário PoE1 processou 140 afixos, peso 108490; o PoE2 falhou inicialmente por flag essence ausente. Correção: valida a flag após excluir resultados com peso zero ou grupo bloqueado, mantendo recusa estrita para afixo elegível. Nenhuma regra ou flag é inventada. Quatro novos testes e suíte 959 aprovados localmente. Patch dos catálogos ainda não confirmado. A nova consulta deve ser revisada em Actions.
