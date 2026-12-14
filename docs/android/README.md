# Android Lab 3
Abra index.html em um navegador compatível com HTML local ou no GitHub Pages, caso habilitado. Sem serviços externos. Não é o overlay desktop.
 
Novidades: lista de compras com estoque e custos decimais exatos; fronteira Pareto para DPS/EHP/custo; sorteio sem truncar as 792 combinações; invalidação de resultados ao mudar o escopo. Valores de exemplo são fictícios; compatibilidade de gemas, mercado e métricas dependem de dados confirmados.
 
## Reproduzir
```bash
python -m pip install playwright==1.57.0
python -m playwright install chromium
python tests/android_lab3_smoke.py docs/android/index.html --report android-test-report.json
```
Somente para ambientes que bloqueiam navegação, acrescente `--simulated-storage` (teste de armazenamento simulado, não equivale a armazenamento real). O teste não precisa acessar o jogo.
 
[Relatório local: 101 verificações](TESTES_LOCAL.json). O relatório local usou armazenamento simulado devido a restrição de navegação. Android físico ainda pendente. Os sete gates do desktop continuam abertos.
