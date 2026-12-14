# Validação Windows e Linux

A revisão de compatibilidade da v0.63-dev contém 387 arquivos do kit, com os testes de portabilidade corrigidos e uma cópia ZIP verificada na pasta [dist](dist/).

## Testes reais no GitHub Actions

- **Offline regression**: Windows e Ubuntu, Python 3.11 e 3.13, testes unitários e backend HTTP simulado.
- **Native GUI compatibility**: Windows e Ubuntu, Python 3.13, manifesto, preflight Linux em Xvfb e três smokes de interface nativa.
- [Execuções GitHub Actions](https://github.com/suicidalhog/Poe-tools/actions).

Primeiro ciclo: Ubuntu 3.11 e 3.13 aprovados, GUI nativa Windows e Ubuntu aprovada. A regressão Windows encontrou três problemas de portabilidade dos testes: detecção de Wayland dependente do host, decodificação de JSON e amostras consecutivas de relógio monotônico. Os três foram corrigidos, com 871 testes locais aprovados e novo teste de sessão Windows. Veja os resultados do novo commit no Actions.

- [Primeira regressão offline](https://github.com/suicidalhog/Poe-tools/actions/runs/49307889937)
- [Primeiros smokes gráficos](https://github.com/suicidalhog/Poe-tools/actions/runs/49307889854)

A aprovação do CI não certifica gameplay, Wayland puro, GPU/FPS, desempenho físico ou os sete critérios da versão 1.0.

## Teste por um colaborador Linux

Baixe o ZIP corrigido em dist ou clone este repositório e siga README.md e Documentacao/40_LINUX_HANDOFF_063.md. Execute como usuário normal. Devolva apenas o ZIP de diagnóstico revisado em canal privado; nunca publique tokens, perfis ou logs privados em issues ou commits.

SHA-256 do ZIP corrigido: `1bc11e8b11442a89e11351de18dd559317dc7d1ad8203035c4d09a0130be88b5`.

O manifesto cobre o kit, não os arquivos adicionais específicos da publicação GitHub.
