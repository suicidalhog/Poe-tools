# 34 | v0.57-dev — requisitos de gemas e equipamentos

## Fonte e escopo
Documentação consultada: https://github.com/repoe-fork/repoe/blob/master/RePoE/docs/gems.md e https://repoe-fork.github.io/ . A exportação PoE1 completa `gems.json` descreve efeitos, base_item, static, per_level, required_level e stat_requirements. Não é a mesma coisa que o arquivo minimal ou o schema PoE2. Não redistribuímos dados de jogo; confirme licença e autorização do arquivo. O patch da árvore PoB e revisão da exportação precisam ser verificados pelo operador. Hash de conteúdo JSON canônico não é assinatura da fonte nem hash de bytes originais.

## Importação
1. Obtenha `gems.json` PoE1 completo da revisão autorizada, conforme a documentação da fonte. Guarde a referência exata. O programa não baixa automaticamente nem atualiza a origem nesta versão.
2. Dentro de Wraeclast_Overlay, execute (substitua caminhos, patch e revisão):

```
python -B gem_source.py --local gems.json --patch 3_27 --revision REVISAO_CONFIRMADA --out requisitos_poe1.json --confirm
```

O exemplo de patch é ilustrativo. A saída não sobrescreve arquivo existente e não contém a build ou conta do jogador. Tamanho limitado a 2 MiB; entrada a 24 MiB. Requisitos de campos estáticos e por nível são combinados apenas se não conflitarem; valores ausentes permanecem null. Exclui IDs de base ambíguos, efeitos secundários e bases não liberadas; requer is_support booleano. Registro de formato desconhecido pode ser recusado. Se nenhum registro for compatível, não gera catálogo.
3. Build Intelligence > Requisitos e recursos > Importar requisitos JSON. O mesmo catálogo funciona em Upgrades por déficits > Importar catálogo no lote. Exige PoE1, patch idêntico, gemId igual ao base_item.id, skillId igual ao ID do efeito, nível explícito, qualidade 0 e qualidade padrão/ausente. Não há correspondência por nome. Qualidade diferente, IDs não equivalentes e outros casos ficam desconhecidos. Conflito com requisito declarado recusa a importação inteira; não sobrescreve.
4. No checklist individual, Requisitos do texto dos itens lê somente o bloco inglês explícito Requirements: reconhecido pelo parser anterior. Confirme se o bloco é aplicável ao cenário. Campos omitidos permanecem null; não converte drop_level em requisito, nem presume ausência de condições/modificadores. Não é catálogo automático de equipamentos.
5. Revise, confirme e publique no Advisor da sessão se desejado. O ranking continua exigindo checklist completo e métricas/custos comparáveis. Nada disso comprova compatibilidade de gemas, atributos finais ou reserva real.

## Validação e lacunas
13 testes novos: normalização, níveis, IDs, qualidade, ambiguidades, integridade, escopo, conflitos, comando local sem sobrescrita, extração explícita de requisitos de itens; smoke 057 verifica importação individual e em lote e build original intacta. Fixtures sintéticas; nenhum catálogo real está incluído ou certificado. PoE2 requer adaptador específico para requisitos reais e regras verificadas, não pesos tratados como requisitos. Catálogos reais de equipamentos, preços e motores ainda pendentes. Sete gates preservados.
