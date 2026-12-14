# Wraeclast Overlay v0.66-dev
Assistente externo para Path of Exile 1/2. Versão de desenvolvimento, não v1.0. Não controla o jogo.

## Novo na v0.66-dev
Análise offline de frametime CSV, por processo/swapchain, via interface nativa e CLI; percentis, 1% low e orçamento por FPS. [Guia](Documentacao/43_FRAMETIME_066.md). Cache de buscas anterior preservado. Código desktop Windows/Linux; laboratório Android preservado no repositório, fora desta rodada.

## Linux — começo rápido
Python 3.11+, Tkinter e SQLite. Sem dependências pip obrigatórias. Use uma sessão X11/XWayland, como usuário normal.

```sh
cd Wraeclast_Overlay
sh INICIAR_LINUX.sh --check
sh INICIAR_LINUX.sh --teste
```

`--teste` usa perfil temporário offline, removido ao fechar. Uso persistente: `sh INICIAR_LINUX.sh --offline`. Na raiz, com o overlay fechado, execute `sh GERAR_RETORNO_LINUX.sh --quick` ou retire `--quick` para coleta completa. Revise o ZIP de retorno e envie junto ao formulário preenchido, nunca publique logs privados.

[Guia Linux e publicação](Documentacao/40_LINUX_HANDOFF_063.md) · [Manual](LEIA-ME.md) · [Estado](PROJECT_STATE.md)

## GitHub Actions
A revisão de compatibilidade da v0.63-dev corrigiu três problemas de portabilidade dos testes (Wayland, UTF-8 e intervalo monotônico). Consulte [Actions](https://github.com/suicidalhog/Poe-tools/actions) para resultados por commit; [CI.md](https://github.com/suicidalhog/Poe-tools/blob/main/CI.md) no repositório descreve a matriz. A aprovação do CI não certifica gameplay real.
