"""Tkinter window: official GGG account login + stash/character sync.

Everything here is a manual, user-triggered action -- there is no
background polling, timer, or scheduled sync anywhere in this module or
in ``ggg_auth.py``/``ggg_sync.py``, on purpose: GGG's terms of use
(checked live while building this feature -- see ``ggg_auth.py``'s
module docstring) forbid automated/unattended use of this API. The
required "This product isn't affiliated with or endorsed by Grinding
Gear Games in any way" disclaimer is shown directly in this window,
not just in the README, since this is the window that actually talks
to the API.

Credentials (the registered client_id, the access/refresh tokens) are
stored only in the user's local SQLite database -- see ``ggg_auth.py``.
"""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import ggg_auth
import ggg_sync
from core import connect_database

_DISCLAIMER = (
    "Este produto não é afiliado nem endossado pela Grinding Gear Games de forma alguma.\n"
    "Login e sincronização só acontecem quando você clica nos botões abaixo -- nada aqui "
    "roda automaticamente ou em segundo plano, e o client_id/tokens ficam salvos apenas "
    "no seu banco de dados local."
)


class GggSyncWindow(tk.Toplevel):
    def __init__(self, master, db_path):
        super().__init__(master)
        self.db_path = db_path
        self.conn = connect_database(db_path)
        self.title("Conectar conta PoE (API oficial)")
        self.geometry("560x420")
        self._progress_queue: "queue.Queue[tuple]" = queue.Queue()
        self._build()
        self._refresh_status()

    # -- layout ------------------------------------------------------

    def _build(self):
        banner = ttk.Label(self, text=_DISCLAIMER, wraplength=520, justify="left", padding=8)
        banner.pack(fill="x")

        config = ggg_auth.load_app_config(self.conn)

        config_frame = ttk.LabelFrame(self, text="Configuração (feita uma vez)", padding=8)
        config_frame.pack(fill="x", padx=8, pady=4)

        ttk.Label(config_frame, text="client_id (já registrado com a GGG):").grid(row=0, column=0, sticky="w")
        self.client_id_var = tk.StringVar(value=(config or {}).get("client_id", ""))
        ttk.Entry(config_frame, textvariable=self.client_id_var, width=40).grid(row=0, column=1, sticky="w", padx=4)

        ttk.Label(config_frame, text="E-mail de contato (exigido no User-Agent):").grid(row=1, column=0, sticky="w")
        self.contact_var = tk.StringVar(value=(config or {}).get("contact", ""))
        ttk.Entry(config_frame, textvariable=self.contact_var, width=40).grid(row=1, column=1, sticky="w", padx=4)

        ttk.Label(config_frame, text="Porta de redirecionamento local:").grid(row=2, column=0, sticky="w")
        self.port_var = tk.StringVar(value="8080")
        ttk.Entry(config_frame, textvariable=self.port_var, width=10).grid(row=2, column=1, sticky="w", padx=4)

        ttk.Button(config_frame, text="Salvar configuração", command=self._save_config).grid(
            row=3, column=0, columnspan=2, pady=(6, 0), sticky="w",
        )

        login_frame = ttk.LabelFrame(self, text="Login", padding=8)
        login_frame.pack(fill="x", padx=8, pady=4)
        self.login_status_var = tk.StringVar(value="")
        ttk.Label(login_frame, textvariable=self.login_status_var).pack(anchor="w")
        self.login_btn = ttk.Button(login_frame, text="Conectar conta PoE (abre o navegador)", command=self._start_login)
        self.login_btn.pack(anchor="w", pady=(4, 0))

        sync_frame = ttk.LabelFrame(self, text="Sincronizar", padding=8)
        sync_frame.pack(fill="x", padx=8, pady=4)
        ttk.Label(sync_frame, text="Liga:").grid(row=0, column=0, sticky="w")
        self.league_var = tk.StringVar(value="Standard")
        ttk.Entry(sync_frame, textvariable=self.league_var, width=16).grid(row=0, column=1, sticky="w", padx=4)

        self.sync_stash_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(sync_frame, text="Sincronizar stash", variable=self.sync_stash_var).grid(
            row=1, column=0, columnspan=2, sticky="w",
        )
        self.sync_characters_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(sync_frame, text="Sincronizar personagens", variable=self.sync_characters_var).grid(
            row=2, column=0, columnspan=2, sticky="w",
        )
        self.sync_btn = ttk.Button(sync_frame, text="Sincronizar agora", command=self._start_sync)
        self.sync_btn.grid(row=3, column=0, columnspan=2, pady=(6, 0), sticky="w")

        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.pack(fill="x", padx=8, pady=(4, 0))

        self.result_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.result_var, wraplength=520, justify="left", padding=8).pack(fill="x")

    def destroy(self):
        self.conn.close()
        super().destroy()

    # -- config / status ----------------------------------------------

    def _save_config(self):
        client_id = self.client_id_var.get().strip()
        contact = self.contact_var.get().strip()
        if not client_id or not contact:
            messagebox.showwarning("Dados incompletos", "Informe o client_id e um e-mail de contato.")
            return
        ggg_auth.save_app_config(self.conn, client_id=client_id, contact=contact)
        messagebox.showinfo("Salvo", "Configuração salva localmente.")
        self._refresh_status()

    def _refresh_status(self):
        config = ggg_auth.load_app_config(self.conn)
        if not config:
            self.login_status_var.set("Configuração pendente (preencha client_id + e-mail acima).")
            return
        token = ggg_auth.load_token(self.conn, config["client_id"])
        self.login_status_var.set("Login feito." if token else "Ainda não conectado.")

    # -- login ---------------------------------------------------------

    def _start_login(self):
        config = ggg_auth.load_app_config(self.conn)
        if not config:
            messagebox.showwarning("Configuração pendente", "Salve o client_id e o e-mail de contato primeiro.")
            return
        try:
            port = int(self.port_var.get().strip())
        except ValueError:
            messagebox.showwarning("Porta inválida", "Informe um número de porta válido (ex.: 8080).")
            return

        self.login_btn.configure(state="disabled")
        self.login_status_var.set("Abrindo o navegador para login... conclua o login na aba que abrir.")
        db_path = self.db_path

        def worker():
            try:
                worker_conn = connect_database(db_path)
                try:
                    ggg_auth.login_and_store(
                        worker_conn, client_id=config["client_id"], contact=config["contact"],
                        redirect_port=port,
                    )
                finally:
                    worker_conn.close()
                self._progress_queue.put(("login_done", None))
            except Exception as exc:
                self._progress_queue.put(("login_error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()
        self.after(80, self._poll)

    # -- sync ------------------------------------------------------------

    def _start_sync(self):
        config = ggg_auth.load_app_config(self.conn)
        if not config:
            messagebox.showwarning("Configuração pendente", "Salve o client_id e o e-mail de contato primeiro.")
            return
        league = self.league_var.get().strip()
        if not league:
            messagebox.showwarning("Liga obrigatória", "Informe o nome da liga (ex.: Standard).")
            return
        do_stash = self.sync_stash_var.get()
        do_characters = self.sync_characters_var.get()
        if not do_stash and not do_characters:
            messagebox.showwarning("Nada selecionado", "Marque ao menos stash ou personagens.")
            return

        self.sync_btn.configure(state="disabled")
        self.progress.configure(value=0, maximum=100)
        self.result_var.set("Sincronizando...")
        db_path = self.db_path

        def progress_cb(done, total, label):
            self._progress_queue.put(("sync_progress", done, total, label))

        def worker():
            try:
                worker_conn = connect_database(db_path)
                try:
                    access_token = ggg_auth.get_valid_access_token(
                        worker_conn, client_id=config["client_id"], contact=config["contact"],
                    )
                    user_agent = ggg_auth.build_user_agent(config["client_id"], config["contact"])
                    summary = {}
                    if do_stash:
                        summary["stash"] = ggg_sync.sync_stash(
                            worker_conn, league=league, access_token=access_token,
                            user_agent=user_agent, progress_cb=progress_cb,
                        )
                    if do_characters:
                        summary["characters"] = ggg_sync.sync_characters(
                            worker_conn, access_token=access_token,
                            user_agent=user_agent, progress_cb=progress_cb,
                        )
                finally:
                    worker_conn.close()
                self._progress_queue.put(("sync_done", summary))
            except LookupError as exc:
                self._progress_queue.put(("sync_login_needed", str(exc)))
            except Exception as exc:
                self._progress_queue.put(("sync_error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()
        self.after(80, self._poll)

    # -- shared polling ----------------------------------------------------

    def _poll(self):
        try:
            message = self._progress_queue.get_nowait()
        except queue.Empty:
            self.after(80, self._poll)
            return
        kind = message[0]
        if kind == "login_done":
            self.login_btn.configure(state="normal")
            self._refresh_status()
            messagebox.showinfo("Login concluído", "Conta conectada com sucesso.")
            return
        if kind == "login_error":
            self.login_btn.configure(state="normal")
            self._refresh_status()
            messagebox.showerror("Falha no login", message[1])
            return
        if kind == "sync_progress":
            _, done, total, label = message
            self.progress.configure(maximum=max(total, 1), value=done)
            self.result_var.set(f"Processando: {label} ({done}/{total})")
            self.after(80, self._poll)
            return
        if kind == "sync_done":
            self.sync_btn.configure(state="normal")
            self._show_sync_summary(message[1])
            return
        if kind == "sync_login_needed":
            self.sync_btn.configure(state="normal")
            messagebox.showwarning("Login necessário", message[1])
            self.result_var.set("")
            return
        if kind == "sync_error":
            self.sync_btn.configure(state="normal")
            messagebox.showerror("Falha na sincronização", message[1])
            self.result_var.set("")
            return

    def _show_sync_summary(self, summary: dict):
        lines = []
        if "stash" in summary:
            s = summary["stash"]
            lines.append(
                f"Stash: {s['tabs_processed']} abas, {s['inserted']} itens novos, "
                f"{s['already_known']} já conhecidos."
            )
            if s["errors"]:
                lines.append(f"  Falhas: {len(s['errors'])} aba(s) -- {'; '.join(s['errors'][:3])}")
        if "characters" in summary:
            c = summary["characters"]
            lines.append(
                f"Personagens: {c['characters_processed']} processados, {c['inserted']} itens novos, "
                f"{c['already_known']} já conhecidos."
            )
            if c["errors"]:
                lines.append(f"  Falhas: {len(c['errors'])} personagem(ns) -- {'; '.join(c['errors'][:3])}")
        self.result_var.set("\n".join(lines) or "Nada para sincronizar.")
