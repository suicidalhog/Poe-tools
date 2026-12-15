# 0.70 — Memória gráfica WDDM e CI desktop

Diagnóstico → GPU / VRAM → Medir GPU. No Windows a consulta usa o PowerShell do sistema (sem perfil, sem interação, sem shell intermediário), Get-CimInstance da classe Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory, limitada a 32 instâncias e timeout 8 s. As propriedades DedicatedUsage e SharedUsage são apresentadas separadamente, em MiB; zero é diferente de dado ausente. O identificador LUID/phys não é nome comercial. Não há inferência de capacidade nem porcentagem de uso no WDDM. Não some NVIDIA SMI e WDDM: podem representar o mesmo dispositivo. Não some memória gráfica compartilhada à RSS do processo. O contador depende de driver/WDDM e pode não existir; sem suporte, o relatório informa indisponibilidade.

A consulta ocorre somente ao clicar em Medir GPU, no worker compartilhado. Não há captura residente, coleta de processos, instalação de drivers ou alteração do sistema. Linux AMDGPU e NVIDIA opcional foram preservados.

Referências: [Microsoft DirectX — GPU no Gerenciador de Tarefas](https://devblogs.microsoft.com/directx/gpus-in-the-task-manager/), [Crossbench — classe CIM e propriedades](https://chromium.googlesource.com/crossbench/+/9c5f33ea4cc797b654b3c6db4edb0a2aac43156a/tests/crossbench/plt/test_win.py).

Testes: python -B -m unittest -q test_gpu_monitor test_gpu_windows; xvfb-run -a python -B smoke_069_gpu_ui.py no Linux, sem xvfb no Windows. Testes simulam respostas, falha e timeout; não certificam contador em GPU física. Compare com o Gerenciador de Tarefas no mesmo instante, considerando diferentes intervalos de amostragem.

CI desktop: checkout v5 e setup-python v6 usam Node.js 24, sem alterar a matriz Python. Manifesto de publicação atualizado. Android não alterado.
