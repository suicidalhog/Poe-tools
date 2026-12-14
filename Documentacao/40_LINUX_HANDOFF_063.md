# 40 | Handoff Linux e publicação 0.63-dev

Extraia o ZIP completo. Não use root para executar o overlay. Python 3.11+, Tkinter e SQLite são necessários; consulte os pacotes da distribuição (`python3-tk` no Debian/Ubuntu, `python3-tkinter` no Fedora, `tk` no Arch). Não há instalação automática.

```sh
cd Wraeclast_Overlay
sh INICIAR_LINUX.sh --headless-check
sh INICIAR_LINUX.sh --check
sh INICIAR_LINUX.sh --teste
sh INICIAR_LINUX.sh --offline
```

Wayland puro, fixação sobre o jogo, hotkeys globais Linux e desempenho físico não certificados. Use XWayland quando disponível. Registre falhas sanitizadas e a distribuição. Não contorne permissões do compositor.

## Retorno
Feche o aplicativo e, na raiz, execute `sh GERAR_RETORNO_LINUX.sh` (ou `--quick` para testes sem GUI e benchmark). Revise `RETORNO_AUTOMATICO_REVISAR.zip` e preencha `PREENCHER_RETORNO.md` separadamente. Nunca envie console privado, credenciais, perfis ou clipboard. Testes de motores e fontes externas são opt-in conforme LEIA-ME. Sete gates continuam abertos.

## Publicação opcional

**Atualização:** o repositório dedicado [Poe-tools](https://github.com/suicidalhog/Poe-tools) foi publicado. O ZIP nesta revisão inclui correções dos testes encontradas pelo GitHub Actions. As instruções abaixo descrevem o publicador original para criar outro repositório; não o utilize para sobrescrever o existente.

Contexto histórico da primeira entrega: o conector disponível não permitia criar repositórios. O publicador exige Git, GitHub CLI autenticada e identidade Git configurada. Por padrão, cria repositório privado; o proprietário pode convidar o colaborador. Use `--public` somente se desejar publicar código para qualquer pessoa. Não reutiliza repositório existente e não há force push. Verifica hashes e copia exclusivamente os arquivos da entrega a uma pasta temporária; não usa dados de perfil nem arquivos extras.

```sh
python3 -B PUBLICAR_GITHUB.py
# após gh auth login:
python3 -B PUBLICAR_GITHUB.py --repo SEU_USUARIO/Wraeclast-Overlay --publish
```

Se o nome existir, escolha outro; em caso de falha parcial consulte o repositório antes de tentar novamente. Não coloque segredos no código ou em argumentos. A publicação real ainda não foi validada.

## Cache
Metadados de cache com timestamps ou max-age inválidos e cabeçalhos não textuais/multilinha são recusados. A entrada é tratada como cache miss, em vez de falhar em TTL ou cabeçalhos condicionais. Não corrige DNS externo.
