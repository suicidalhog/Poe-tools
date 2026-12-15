# GPU / VRAM — v0.69-dev

Acesse Diagnóstico → GPU / VRAM → Medir GPU. Não há coleta em background, histórico automático ou alteração de driver/jogo. A consulta usa o worker compartilhado, sem fila. Fechar a janela encerra o polling; uma consulta já iniciada pode terminar após fechar (NVIDIA: timeout de 5 s). O módulo não requer root.

- Linux AMDGPU: `/sys/class/drm/cardN/device`, vendor 0x1002, driver amdgpu; `gpu_busy_percent`, `mem_info_vram_used`, `mem_info_vram_total`. VRAM em bytes convertida para MiB; não equivale à memória compartilhada total de uma iGPU. Até 32 entradas DRM.
- NVIDIA Linux/Windows: opção desmarcada por padrão. Marque apenas se confia no `nvidia-smi` instalado no PATH absoluto. Uma consulta CSV, sem shell, timeout de 5 s, resposta acima de 64 KiB rejeitada após captura. Até 32 dispositivos. Nenhum software instalado automaticamente.
- Windows AMD/Intel, Linux Intel/outros: sem provedor de utilização nesta versão. Ausência de contador não significa 0%.
- As amostras são do dispositivo inteiro, não do processo PoE ou do overlay. Não representam benchmark de FPS, causalidade, temperatura ou uso completo da RAM compartilhada.

Referências: [AMDGPU sysfs](https://docs.kernel.org/gpu/amdgpu/driver-misc.html), [NVIDIA SMI](https://docs.nvidia.com/deploy/nvidia-smi/).

Testes: `python -B -m unittest test_gpu_monitor -v`; `python -B smoke_069_gpu_ui.py` em sessão gráfica. Hardware simulado nos testes; host local sem contadores suportados. Benchmark pontual fixture de uma placa: 1,14 ms / 16.124 bytes de pico de alocações Python (não é RSS). Sem prometer desempenho físico.
