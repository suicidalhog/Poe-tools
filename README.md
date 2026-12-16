# Wraeclast Overlay v0.73-dev
Assistente externo para Path of Exile 1/2. Versão de desenvolvimento, não v1.0. Não controla o jogo.

## Novo na v0.73-dev
Auditoria de catálogos: painel Craft Pool, CLI por estado e matriz de classes em CI com relatório dos afixos de origem ambígua. O cálculo continua estrito; nenhum gate liberado. [Guia](Documentacao/50_CATALOG_AUDIT_073.md).

## Novo na v0.72-dev
Anoint/Instill com catálogo declarado, custos de histórico e empacotamento automatizado com testes da extração em Windows/Linux. [Guia](Documentacao/49_ANOINT_RELEASE_072.md). Gates de 1.0 continuam abertos.

## Novo na v0.71-dev
Gaming adaptativo: a fila reduz consultas após oito ciclos vazios; Client.txt não agenda leituras quando pausado. [Guia](Documentacao/48_ADAPTIVE_GAMING_071.md).

## Novo na v0.70-dev
GPU / VRAM sob demanda: Linux AMDGPU, memória dedicada/compartilhada WDDM no Windows (AMD/Intel/NVIDIA conforme driver) e NVIDIA opcional em Linux/Windows. Sem percentual ou capacidade pelo WDDM; não some provedores. [Guia WDDM](Documentacao/47_WDDM_GPU_070.md). [Guia](Documentacao/46_GPU_MONITOR_069.md). Performance Advisor: comparação de duas capturas offline em Diagnóstico → Frametime CSV → Comparar 2 CSVs. [Guia](Documentacao/45_PERFORMANCE_COMPARE_068.md). Modo de janela segura, log de visibilidade e correção de assinatura de CSV para Windows. [Guia](Documentacao/44_WINDOW_SAFETY_067.md). Frametime e cache anteriores preservados. Código desktop Windows/Linux; laboratório Android preservado no repositório, fora desta rodada.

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
