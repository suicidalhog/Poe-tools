# 19 | v0.42-dev — compra pronta orientada às metas

## O que mudou
- `craft_ready_offers.py`: a partir de uma coleta autorizada existente, restringe por classe exata do catálogo e ilvl máximo; deduplica texto pela assinatura, conserva menor anúncio, inspeciona até 80 textos mais baratos da classe e apresenta até 10 candidatos. Exige Rare comum, cabeçalhos avançados inequívocos, estado válido e um afixo de mínimo garantido para cada stat. Não soma rolls, não estima chance de roll, não interpreta todos os estados especiais. Os dados de cabeçalho e catálogo podem estar errados; a revisão do texto integral é obrigatória. Nenhuma chamada de rede.
- `craft_target_ui.py`: botões Buscar compra pronta e Aplicar menor anúncio. Use a build ativa, escolha slot, confirme metas, classe e ilvl máximo, importe a coleta no provedor de ofertas e indique moeda comum. Confira o relatório. Somente depois de revisar todos os requisitos, confirme aplicação explícita do menor anúncio. O preço é cenário de aquisição, não mediana ou venda. Outros candidatos podem ser revisados e o preço pode ser digitado como hipótese manual. O cálculo revalida metas, escopo, moeda, coleta, validade e janela de cinco minutos quando combinado com cotações de materiais. Alterar o preço manualmente remove o vínculo automático. Sem compra automática.
- O catálogo é apenas o modelo local não certificado. O ranking não prova disponibilidade, DPS, adequação de implicits, tiers ou requisitos adicionais; não representa busca global. Um resultado vazio não prova inexistência no mercado.
- `GERAR_RETORNO.py` identifica 0.42-dev; os iniciadores e o formato de retorno anterior foram preservados. O novo smoke é incluído no coletor.

## Critérios de teste externo
1. Importar catálogo e coleta autorizados do mesmo patch/jogo/liga; registrar hashes e unidade. Verificar um item que atende e outro que não atende às metas, incluindo afixo híbrido e caso ambíguo.
2. Comparar os candidatos com a interface oficial autorizada e com o PoB, confirmando atributos reais, base, rolls e preço anunciado. Não registrar nomes de vendedores.
3. Aplicar preço, executar planejamento, comparar com custo e probabilidade modelados; substituir a coleta e verificar recusa. Registrar divergências no formulário de retorno.
4. Repetir PoE1/PoE2 e EN/PT conforme disponibilidade. O novo método não traduz nomes de afixos ausentes do catálogo.

Testes desta entrega: 9 testes unitários novos e `smoke_042_ready_ui.py`; consultar `Evidencias/TEST_REPORT_042.json` para a regressão realmente executada. Os gates continuam abertos; o plano de conclusão (18) permanece aplicável. Não houve validação no jogo, mercado ao vivo ou motores reais.
