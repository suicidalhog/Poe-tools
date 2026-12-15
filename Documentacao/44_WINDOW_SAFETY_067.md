# Janela segura e diagnóstico — 0.67-dev

## Linux: reproduzir a falha com logs persistentes
Com o overlay fechado, entre na pasta `Wraeclast_Overlay`:

```sh
sh INICIAR_LINUX.sh --logs
sh INICIAR_LINUX.sh --offline --safe-window --overlay
```

`--safe-window` desativa a fixação do painel e do compacto somente nesta sessão, não muda a preferência salva e usa apenas a interface Tk nativa. O modo não garante comportamento de compositor KDE/Wayland; XWayland continua necessário. Não confundir com `--teste`, que usa perfil descartável. `--offline` conserva perfil e logs existentes e bloqueia consultas externas normais. Ao terminar, revise o trecho relevante de `overlay.log` (e `overlay.log.1`/`.2`, se existirem), remova dados pessoais e envie privadamente. O coletor automático continua sem anexar logs brutos.

Windows PowerShell (na pasta do aplicativo):

```powershell
$env:WRAECLAST_OFFLINE='1'
py -3 -B overlay.py --safe-window --overlay
```

Diagnóstico → Abrir pasta de dados mostra o diretório efetivo. Registros de inicialização incluem versão, sistema, sessão e Tk. Eventos Map/Unmap/Destroy são deduplicados e limitados a 40 por janela (sem captura de tela ou textos de itens); o arquivo tem rotação existente. Fixação solicitada é uma indicação, não confirmação do compositor. Falhas de Tk na inicialização passam a ser registradas. Hotkey de visibilidade também restaura estado iconic.

## CSV
No CI da 0.66, Windows Python 3.13 apresentou falso positivo de arquivo alterado. A comparação direta entre stat(path) e fstat(fd) podia divergir. Agora se comparam assinaturas pelo mesmo método; a reabertura do caminho compara descritores, com checagens antes/depois. O arquivo deve ser regular e fechado, e os limites existentes continuam ativos. Proteção best-effort contra mudanças normais, não snapshot transacional de um arquivo hostil. Teste simula IDs diferentes entre APIs; teste POSIX substitui arquivo aberto. Não certifica captura real PresentMon.

## Validação
911 testes locais e cinco smokes direcionados, backend fixture. CI 0.66: 5 de 6; CI da nova versão deve ser consultado por commit. Sem dependências, polling ou alterações Android. Não houve reprodução física da falha KDE; o modo seguro é mitigação e instrumento de diagnóstico, não diagnóstico confirmado.
