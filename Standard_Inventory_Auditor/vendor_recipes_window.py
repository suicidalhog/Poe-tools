"""Tkinter window: vendor-recipe progress (Chaos/Regal full rare set) and low-value flagging.

Entirely local/offline -- reads only what's already in the database
(no network calls of its own). See ``vendor_recipes.py``'s module
docstring for exactly what is and isn't modeled, and why.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from core import connect_database
import vendor_recipes as vr

_SLOT_LABELS = {
    "helmet": "Elmo", "body_armour": "Peitoral", "gloves": "Luvas", "boots": "Botas",
    "belt": "Cinto", "amulet": "Amuleto", "ring_pairs": "Par de anéis", "weapon": "Arma(s)",
}


class VendorRecipesWindow(tk.Toplevel):
    def __init__(self, master, db_path):
        super().__init__(master)
        self.db_path = db_path
        self.conn = connect_database(db_path)
        self.title("Receitas de vendor e itens de baixo valor")
        self.geometry("620x520")
        self._build()
        self.refresh()

    def destroy(self):
        self.conn.close()
        super().destroy()

    def _build(self):
        banner = ttk.Label(
            self,
            text=(
                "Só lê o que já está no banco local -- não faz nenhuma consulta nova. "
                "Nunca decide por você: mostra o que as regras permitem hoje, você decide o que vender."
            ),
            wraplength=580, justify="left", padding=8,
        )
        banner.pack(fill="x")

        recipe_frame = ttk.LabelFrame(self, text="Conjunto raro completo (receita de Caos / Regal)", padding=8)
        recipe_frame.pack(fill="x", padx=8, pady=4)
        ttk.Button(recipe_frame, text="Atualizar", command=self.refresh).pack(anchor="e")

        self.chaos_tree = ttk.Treeview(recipe_frame, columns=("slot", "count"), show="headings", height=8)
        self.chaos_tree.heading("slot", text="Posição")
        self.chaos_tree.heading("count", text="Disponível")
        self.chaos_tree.pack(fill="x", pady=(4, 0))
        self.chaos_summary_var = tk.StringVar(value="")
        ttk.Label(recipe_frame, textvariable=self.chaos_summary_var, wraplength=580, justify="left").pack(
            anchor="w", pady=(4, 8),
        )

        self.regal_tree = ttk.Treeview(recipe_frame, columns=("slot", "count"), show="headings", height=8)
        self.regal_tree.heading("slot", text="Posição")
        self.regal_tree.heading("count", text="Disponível")
        self.regal_tree.pack(fill="x")
        self.regal_summary_var = tk.StringVar(value="")
        ttk.Label(recipe_frame, textvariable=self.regal_summary_var, wraplength=580, justify="left").pack(
            anchor="w", pady=(4, 0),
        )

        low_value_frame = ttk.LabelFrame(self, text="Itens de baixo valor (já precificados)", padding=8)
        low_value_frame.pack(fill="both", expand=True, padx=8, pady=4)

        controls = ttk.Frame(low_value_frame)
        controls.pack(fill="x")
        ttk.Label(controls, text="Limite (chaos):").pack(side="left")
        self.threshold_var = tk.StringVar(value="1")
        ttk.Entry(controls, textvariable=self.threshold_var, width=8).pack(side="left", padx=4)
        ttk.Button(controls, text="Buscar", command=self.refresh).pack(side="left", padx=4)

        self.low_value_tree = ttk.Treeview(
            low_value_frame, columns=("id", "name", "category", "price"), show="headings",
        )
        for col, text, width in [
            ("id", "ID", 50), ("name", "Nome/base", 220), ("category", "Categoria", 130), ("price", "Preço (chaos)", 100),
        ]:
            self.low_value_tree.heading(col, text=text)
            self.low_value_tree.column(col, width=width, anchor="w")
        self.low_value_tree.pack(fill="both", expand=True, pady=(4, 0))

    def refresh(self):
        try:
            threshold = float(self.threshold_var.get().replace(",", "."))
        except ValueError:
            threshold = 1.0

        chaos = vr.find_full_rare_set_progress(self.conn, ilvl_min=vr.CHAOS_ILVL_RANGE[0], ilvl_max=vr.CHAOS_ILVL_RANGE[1])
        regal = vr.find_full_rare_set_progress(self.conn, ilvl_min=vr.REGAL_ILVL_RANGE[0], ilvl_max=vr.REGAL_ILVL_RANGE[1])
        self._fill_tree(self.chaos_tree, chaos)
        self._fill_tree(self.regal_tree, regal)
        self.chaos_summary_var.set(
            f"Conjuntos completos montáveis agora (ilvl 60-74, vira Caos): {chaos['complete_sets_assemblable']}. "
            f"Gargalo: {', '.join(_SLOT_LABELS.get(s, s) for s in chaos['bottleneck_slots'])}."
        )
        self.regal_summary_var.set(
            f"Conjuntos completos montáveis agora (ilvl 75-100, vira Regal): {regal['complete_sets_assemblable']}. "
            f"Gargalo: {', '.join(_SLOT_LABELS.get(s, s) for s in regal['bottleneck_slots'])}."
        )

        for row in self.low_value_tree.get_children():
            self.low_value_tree.delete(row)
        for item in vr.flag_low_value_items(self.conn, threshold_chaos=threshold):
            name = item.get("item_name") or item.get("base_name") or "(sem nome)"
            self.low_value_tree.insert(
                "", "end", values=(item["id"], name, item.get("category") or "", f"{item['price_chaos']:.2f}"),
            )

    def _fill_tree(self, tree: ttk.Treeview, result: dict):
        for row in tree.get_children():
            tree.delete(row)
        for slot, count in result["slot_counts"].items():
            tree.insert("", "end", values=(_SLOT_LABELS.get(slot, slot), count))
