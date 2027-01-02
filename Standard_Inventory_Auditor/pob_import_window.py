"""Tkinter window: import a Path of Building code/URL and cross-reference its gear.

Runs the network fetch (only needed for a pobb.in/pastebin URL -- a
pasted raw code never touches the network) on a background thread, same
pattern as ``ggg_sync_window.py`` / ``currency_converter_window.py``.
"""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from core import connect_database
import pob_import as pob

APP_VERSION = "0.1"


class PobImportWindow(tk.Toplevel):
    def __init__(self, master, db_path):
        super().__init__(master)
        self.db_path = db_path
        self.conn = connect_database(db_path)
        self.title("Importar build do Path of Building")
        self.geometry("720x560")
        self._progress_queue: "queue.Queue[tuple]" = queue.Queue()
        self._item_sets: list[dict] = []
        self._build()

    def destroy(self):
        self.conn.close()
        super().destroy()

    def _build(self):
        banner = ttk.Label(
            self,
            text=(
                "Cole o código de importação do Path of Building, ou um link do pobb.in/pastebin. "
                "Só únicos são conferidos com 'tem/falta' (nome exato) -- raros e mágicos têm mods "
                "próprios e só aparecem como informação, nunca como 'já tenho'."
            ),
            wraplength=680, justify="left", padding=8,
        )
        banner.pack(fill="x")

        input_frame = ttk.Frame(self, padding=(8, 0))
        input_frame.pack(fill="x")
        self.source_var = tk.StringVar(value="")
        ttk.Entry(input_frame, textvariable=self.source_var).pack(side="left", fill="x", expand=True)
        ttk.Button(input_frame, text="Importar", command=self._start_import).pack(side="left", padx=4)

        self.status_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.status_var, wraplength=680, justify="left", padding=8).pack(fill="x")

        set_frame = ttk.Frame(self, padding=(8, 0))
        set_frame.pack(fill="x")
        ttk.Label(set_frame, text="Conjunto de itens:").pack(side="left")
        self.set_combo = ttk.Combobox(set_frame, state="readonly", width=40)
        self.set_combo.pack(side="left", padx=4)
        self.set_combo.bind("<<ComboboxSelected>>", lambda _event: self._show_selected_set())

        self.tree = ttk.Treeview(self, columns=("slot", "status", "detail"), show="headings", height=10)
        self.tree.heading("slot", text="Posição")
        self.tree.heading("status", text="Status")
        self.tree.heading("detail", text="Item do build")
        self.tree.column("slot", width=160, anchor="w")
        self.tree.column("status", width=100, anchor="w")
        self.tree.column("detail", width=420, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=8, pady=(4, 4))

        ttk.Label(
            self,
            text=(
                "Gemas do conjunto de habilidades ativo (só pelo nome -- "
                "nível e qualidade da gema não são conferidos, ver README)."
            ),
            wraplength=680, justify="left", padding=(8, 4),
        ).pack(fill="x")
        self.gem_tree = ttk.Treeview(self, columns=("name", "type", "status"), show="headings", height=8)
        self.gem_tree.heading("name", text="Gema")
        self.gem_tree.heading("type", text="Tipo")
        self.gem_tree.heading("status", text="Status")
        self.gem_tree.column("name", width=320, anchor="w")
        self.gem_tree.column("type", width=140, anchor="w")
        self.gem_tree.column("status", width=140, anchor="w")
        self.gem_tree.pack(fill="both", expand=True, padx=8, pady=(4, 8))

        self.after(100, self._poll)

    def _start_import(self):
        source = self.source_var.get().strip()
        if not source:
            messagebox.showinfo("Nada para importar", "Cole um código de importação ou um link do PoB primeiro.")
            return
        self.status_var.set("Importando...")
        user_agent = f"poe-standard-inventory-auditor/{APP_VERSION} (PoB import feature)"

        def worker():
            try:
                worker_conn = connect_database(self.db_path)
                xml_text = pob.fetch_build_xml(source, user_agent=user_agent)
                parsed = pob.parse_build_items(xml_text)
                for item_set in parsed["item_sets"]:
                    item_set["results"] = pob.cross_reference_slots(worker_conn, item_set["slots"])
                skills = pob.parse_build_skills(xml_text)
                parsed["gem_results"] = pob.cross_reference_gems(worker_conn, skills["gems"])
                worker_conn.close()
                self._progress_queue.put(("done", parsed))
            except Exception as exc:  # noqa: BLE001 -- surfaced to the user, not swallowed
                self._progress_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _poll(self):
        try:
            while True:
                kind, payload = self._progress_queue.get_nowait()
                if kind == "done":
                    self._on_imported(payload)
                elif kind == "error":
                    self.status_var.set(f"Erro ao importar: {payload}")
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _on_imported(self, parsed: dict):
        self._item_sets = parsed["item_sets"]
        self._show_gems(parsed.get("gem_results", []))
        if not self._item_sets:
            self.status_var.set("Build importado, mas não encontrei nenhum <ItemSet> nele.")
            self.set_combo["values"] = ()
            for row in self.tree.get_children():
                self.tree.delete(row)
            return
        self.status_var.set(f"Build importado: {len(self._item_sets)} conjunto(s) de itens encontrado(s).")
        self.set_combo["values"] = [item_set["title"] for item_set in self._item_sets]
        self.set_combo.current(parsed["active_index"])
        self._show_selected_set()

    def _show_gems(self, gem_results: list[dict]):
        for row in self.gem_tree.get_children():
            self.gem_tree.delete(row)
        status_labels = {"tem": "Você tem", "falta": "Falta"}
        type_labels = {True: "Suporte", False: "Principal/ativa"}
        for entry in gem_results:
            self.gem_tree.insert(
                "", "end",
                values=(
                    entry["name"],
                    type_labels[entry["is_support"]],
                    status_labels.get(entry["status"], entry["status"]),
                ),
            )

    def _show_selected_set(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        index = self.set_combo.current()
        if index < 0 or index >= len(self._item_sets):
            return
        status_labels = {"tem": "Você tem", "falta": "Falta", "nao_verificavel": "Info (não verificável)"}
        for entry in self._item_sets[index]["results"]:
            detail = entry["item_name"] or entry["base_name"] or "(sem nome)"
            self.tree.insert(
                "", "end",
                values=(entry["slot"], status_labels.get(entry["status"], entry["status"]), detail),
            )
