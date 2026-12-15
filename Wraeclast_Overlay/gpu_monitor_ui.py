"""Native on-demand GPU dialog; no idle timer and no automatic vendor tool."""
import queue
import tkinter as tk
from tkinter import ttk
from demand_poll import DemandPoll
import gpu_monitor as gm


def open_gpu(app):
    old = getattr(app, 'gpu_window', None)
    if old is not None and old.winfo_exists():
        old.lift(); return old
    w = tk.Toplevel(app.r); app.gpu_window = w
    w.title('GPU • amostra local'); w.geometry('650x430'); w.minsize(450, 300)
    f = ttk.Frame(w, padding=12); f.pack(fill='both', expand=True)
    ttk.Label(f, text='Consulta sob demanda. Windows: memória WDDM via PowerShell do sistema (até 8 s). NVIDIA opcional: nvidia-smi instalado (até 5 s). Não some os provedores.', wraplength=570).pack(anchor='w')
    include = tk.BooleanVar(value=False)
    check = ttk.Checkbutton(f, text='Consultar NVIDIA (opcional)', variable=include); check.pack(anchor='w')
    out = tk.Text(f, wrap='word', state='disabled'); out.pack(fill='both', expand=True, pady=8)
    q = queue.Queue(maxsize=1); busy = False
    def write(text):
        out.configure(state='normal'); out.delete('1.0','end'); out.insert('1.0', text); out.configure(state='disabled')
    def poll():
        nonlocal busy
        try: value = q.get_nowait()
        except queue.Empty: return
        busy = False; button.configure(state='normal'); check.configure(state='normal'); write(value)
    timer = DemandPoll(w, poll, lambda: busy, 200)
    def start():
        nonlocal busy
        if busy: return
        requested = include.get()
        def worker():
            try: value = gm.report(gm.snapshot(requested))
            except Exception as e: value = 'Amostra indisponível: '+type(e).__name__
            q.put_nowait(value)
        try: app.workers.start('GPU sob demanda', worker)
        except (ValueError, RuntimeError) as e: write(str(e)); return
        busy = True; button.configure(state='disabled'); check.configure(state='disabled'); write('Consultando driver…'); timer.start()
    def destroy(e):
        if e.widget is w:
            timer.close()
            if getattr(app, 'gpu_window', None) is w: app.gpu_window = None
    w.bind('<Destroy>', destroy, add='+')
    button = ttk.Button(f, text='Medir GPU', command=start); button.pack(side='left')
    ttk.Button(f, text='Fechar', command=w.destroy).pack(side='right')
    write('Pronto. Nenhuma coleta em andamento.'); return w
