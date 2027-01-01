"""Tkinter window showing crafting-affix suggestions for one item base.

This is the user-facing half of ``craft_lookup.py``. The first lookup
for a league-fresh database downloads RePoE's reference datasets
(mods.min.json is ~15 MB, base_items.min.json ~2 MB) -- that runs in a
background thread with a status label, the same pattern ``app.py``
already uses for importing, so the GUI doesn't freeze while it downloads.
"""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import craft_lookup as cl
from core import connect_database

_STATUS_LABELS = {
    "sem_base": "Nenhum nome de base extraído para este registro.",
    "base_nao_encontrada": "Nenhuma base do RePoE com esse nome exato foi encontrada.",
}


class CraftSuggestionWindow(tk.Toplevel):
    def __init__(self, master, db_path, base_name: str | None, item_level: int | None = None):
        super().__init__(master)
        self.db_path = db_path
        self.base_name = base_name
        self.item_level = item_level
        self.title(f"Sugestão de craft — {base_name or '(sem nome)'}")
        self.geometry("720x560")
        self._progress_queue: "queue.Queue[tuple]" = queue.Queue()
        self._build()
        self._run_lookup(force_refresh=False)

    def _build(self):
        banner = (
            "Sugestão apenas: mostra afixos TECNICAMENTE POSSÍVEIS nesta base hoje, "
            "segundo dados públicos do RePoE (github.com/brather1ng/RePoE) — nunca uma "
            "garantia de craft, nem uma probabilidade real (não modela peso relativo entre "
            "mods concorrentes, nem essências/fósseis/bancada). Stats aparecem com o id "
            "bruto do jogo, não o texto traduzido."
        )
        ttk.Label(self, text=banner, wraplength=680, justify="left", padding=8).pack(fill="x")

        controls = ttk.Frame(self, padding=(8, 0))
        controls.pack(fill="x")
        self.refresh_btn = ttk.Button(
            controls, text="Forçar nova busca dos dados do RePoE", command=lambda: self._run_lookup(force_refresh=True)
        )
        self.refresh_btn.pack(side="left")

        self.status = tk.StringVar(value="Consultando...")
        ttk.Label(self, textvariable=self.status, padding=8).pack(fill="x")

        lists_frame = ttk.Frame(self)
        lists_frame.pack(fill="both", expand=True, padx=8, pady=4)

        prefix_frame = ttk.Frame(lists_frame)
        prefix_frame.pack(side="left", fill="both", expand=True, padx=(0, 4))
        ttk.Label(prefix_frame, text="Prefixos possíveis").pack(anchor="w")
        self.prefix_list = tk.Listbox(prefix_frame)
        self.prefix_list.pack(fill="both", expand=True)

        suffix_frame = ttk.Frame(lists_frame)
        suffix_frame.pack(side="left", fill="both", expand=True, padx=(4, 0))
        ttk.Label(suffix_frame, text="Sufixos possíveis").pack(anchor="w")
        self.suffix_list = tk.Listbox(suffix_frame)
        self.suffix_list.pack(fill="both", expand=True)

    def _run_lookup(self, *, force_refresh: bool):
        self.refresh_btn.configure(state="disabled")
        self.status.set(
            "Consultando RePoE... a primeira busca baixa ~17 MB de dados de referência "
            "e pode levar um tempo, dependendo da conexão."
        )
        self.prefix_list.delete(0, "end")
        self.suffix_list.delete(0, "end")
        base_name = self.base_name
        item_level = self.item_level
        db_path = self.db_path

        def worker():
            try:
                worker_conn = connect_database(db_path)
                try:
                    result = cl.suggest_crafts(
                        worker_conn, base_name=base_name, item_level=item_level, force_refresh=force_refresh,
                    )
                finally:
                    worker_conn.close()
                self._progress_queue.put(("done", result))
            except Exception as exc:
                self._progress_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()
        self.after(80, self._poll)

    def _poll(self):
        try:
            kind, payload = self._progress_queue.get_nowait()
        except queue.Empty:
            self.after(80, self._poll)
            return
        self.refresh_btn.configure(state="normal")
        if kind == "error":
            self.status.set("Falha ao consultar o RePoE.")
            messagebox.showerror("Falha na consulta de craft", payload)
            return
        self._show_result(payload)

    def _show_result(self, result: dict):
        status = result["status"]
        if status != "ok":
            self.status.set(_STATUS_LABELS.get(status, status))
            return
        note = ""
        if result["ambiguous"]:
            note = (
                f" (AVISO: {result['candidate_count']} bases distintas do RePoE compartilham esse "
                "nome -- a lista abaixo é a união dos mods possíveis em qualquer uma delas, o que "
                "pode incluir mais do que é possível na sua base específica.)"
            )
        if result["item_level_filter_applied"]:
            level_note = f" Filtrado por Item Level {result['item_level']} (mods acima desse nível já excluídos)."
        else:
            level_note = " Nível do item não detectado -- lista NÃO filtrada por nível (pode incluir mods que seu item ainda não alcança)."
        self.status.set(
            f"{len(result['prefixes'])} prefixos e {len(result['suffixes'])} sufixos possíveis.{level_note}{note}"
        )
        for mod in result["prefixes"]:
            self.prefix_list.insert("end", _format_mod(mod))
        for mod in result["suffixes"]:
            self.suffix_list.insert("end", _format_mod(mod))


def _format_mod(mod: dict) -> str:
    stats_by_id = {s["stat_id"]: s for s in mod["stats"]}
    lines = mod.get("translated_lines")
    if lines:
        parts = []
        for line in lines:
            if line["text"] is not None:
                # RePoE marks some stats (e.g. engine-internal "dummy"
                # stats) as translating to an intentionally empty
                # string -- that's a real, confident translation, just
                # one with nothing to show, so skip it rather than
                # leaving a stray separator in the display.
                if line["text"]:
                    parts.append(line["text"])
            else:
                # Couldn't confidently translate this group -- fall back to
                # the raw stat id(s) + range for just this line, never the
                # whole mod (see craft_lookup.translate_mod_stats).
                parts.append("; ".join(
                    f"{stat_id} {stats_by_id[stat_id]['min']}-{stats_by_id[stat_id]['max']}"
                    for stat_id in line["stat_ids"]
                ))
        stats = " | ".join(parts)
    else:
        stats = "; ".join(f"{s['stat_id']} {s['min']}-{s['max']}" for s in mod["stats"])
    name = mod["name"] or "(sem nome de afixo)"
    return f"[nível {mod['required_level']:>3}] {name} — {stats}"
