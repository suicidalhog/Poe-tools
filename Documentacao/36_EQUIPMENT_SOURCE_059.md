# 36 | v0.59-dev — bases e modificadores versionados

## Obtenção e uso

Fontes públicas consultadas: https://github.com/repoe-fork/repoe-fork.github.io (PoE1), https://github.com/repoe-fork/poe2 (PoE2), https://github.com/repoe-fork/repoe/blob/master/RePoE/schema/mods.json. As exportações são de terceiros, não um catálogo certificado pela GGG. Confira commit completo e correspondência entre versão de exportação e patch da árvore PoB; não suponha que o mais recente serve para qualquer build. Não redistribua dados sem verificar permissões. O pacote não inclui os dados de jogo.

Na pasta `Wraeclast_Overlay`, substitua `PATCH` pelo identificador da árvore PoB (exemplo de formato: 0_5), `COMMIT` por SHA de 40 caracteres e caminhos pelos reais. Use os arquivos `data/base_items.min.json` e `data/mods.min.json` da MESMA revisão. Sem rede, use `local`; com rede e autorização explícita, `fetch`. O limite por catálogo é 24 MiB; formatos maiores ou divergentes exigem revisão do adaptador. Não contorne a falha.

```sh
python -B equipment_source.py local --game "PoE 2" --patch PATCH --revision COMMIT --bases base_items.min.json --mods mods.min.json --out par.zip --confirm
python -B equipment_source.py fetch --game "PoE 2" --patch PATCH --revision COMMIT --out par.zip --confirm
python -B equipment_source.py inspect --file par.zip
```

Não execute ambos os comandos de criação sobre o mesmo destino. Fetch usa somente HTTPS raw.githubusercontent.com, caminhos fixos por jogo, mesmo SHA para ambos, sem redirect, em modo não offline. Falha de uma parte impede criação do par. Não há autenticação nem scraping de trade. Não há polling automático neste modo.

No Data Hub, selecione **Selecionar bases/mods versionados…**, escolha o ZIP e confirme o patch/revisão. A seleção vale na sessão e por jogo; não altera o cache normal, não grava perfil e não extrai arquivos. Reabra os painéis de crafting. Busca de bases/mods, identificação de afixos, pool, solver de sequências/receitas e Craft por objetivo usam o par selecionado. Craft por objetivo requer coincidência do patch da build ativa; se não for possível identificá-lo, recusa. Outros painéis de item copiado não conhecem o patch e usam o patch declarado. O usuário deve conferir liga e item. A troca de seleção invalida os painéis anteriores. A identidade é revalidada em cada nova leitura; não há fallback silencioso se o arquivo for alterado ou removido. Use **Voltar ao cache móvel** explicitamente para desativar. O exportador de cache antigo recusa o par ativo; conserve o ZIP original.

## Garantias e limites

Hashes SHA-256 dos conteúdos canônicos, manifesto, contagens, limites, origem, jogo e commit são conferidos. Verificação estrutural de afixos ordinários (pesos, grupos, flags, stats, nível) e referência de implícitos de bases ordinárias reconhecidas; registros de outros tipos permanecem no catálogo, não são convertidos nem descartados do denominador. Não prova que todos os estados especiais são modelados; não comprova patch real, autenticidade da exportação local, completude dos pesos ou equivalência mecânica. O manifesto é hash, não assinatura. Data de recebimento não significa atualização do patch. Um catálogo real pode ser recusado por campos não suportados. A seleção faz validação local sob demanda; desempenho com catálogo real não medido. Traduções de mods e receitas especiais continuam separadas e precisam de confirmação do mesmo patch.

## Teste externo e retorno

Teste primeiro com exportação completa autorizada e patch verificado. Registre commit, hashes, contagens, IDs de bases e afixos, item level, regras de geração e divergências em relação ao jogo/PoB. Reproduza seleção, busca e Craft por objetivo. Compare pool e chance com referência independente, incluindo casos de tags e grupos. Envie relatório revisado, não credenciais nem dados de vendedores. Consulte `TEST_REPORT_059.json`; fixtures não aprovam gates. DNS indisponível no ambiente desta entrega. Próximo bloco: fonte autorizada de economia, dados de essências/bancada e validação real dos motores.
