"""Tkinter window: vendor-recipe progress (Chaos/Regal full rare set,
quality-currency, flask tier-upgrade) and low-value flagging.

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

_QUALITY_CATEGORY_LABELS = {
    "gem": "Gemas", "flask": "Frascos (e tinturas)", "weapon": "Armas", "armour": "Armaduras",
}


class VendorRecipesWindow(tk.Toplevel):
    def __init__(self, master, db_path):
        super().__init__(master)
        self.db_path = db_path
        self.conn = connect_database(db_path)
        self.title("Receitas de vendor e itens de baixo valor")
        self.geometry("680x640")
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
            wraplength=640, justify="left", padding=8,
        )
        banner.pack(fill="x")

        controls = ttk.Frame(self, padding=(8, 0))
        controls.pack(fill="x")
        ttk.Button(controls, text="Atualizar tudo", command=self.refresh).pack(anchor="e")

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=4)

        rare_set_tab = ttk.Frame(notebook)
        notebook.add(rare_set_tab, text="Conjunto raro completo")
        self._build_rare_set_tab(rare_set_tab)

        quality_tab = ttk.Frame(notebook)
        notebook.add(quality_tab, text="Qualidade")
        self._build_quality_tab(quality_tab)

        low_value_tab = ttk.Frame(notebook)
        notebook.add(low_value_tab, text="Baixo valor")
        self._build_low_value_tab(low_value_tab)

    def _build_rare_set_tab(self, parent):
        recipe_frame = ttk.LabelFrame(parent, text="Receita de Caos / Regal", padding=8)
        recipe_frame.pack(fill="x", padx=4, pady=4)

        self.chaos_tree = ttk.Treeview(recipe_frame, columns=("slot", "count"), show="headings", height=8)
        self.chaos_tree.heading("slot", text="Posição")
        self.chaos_tree.heading("count", text="Disponível")
        self.chaos_tree.pack(fill="x", pady=(4, 0))
        self.chaos_summary_var = tk.StringVar(value="")
        ttk.Label(recipe_frame, textvariable=self.chaos_summary_var, wraplength=600, justify="left").pack(
            anchor="w", pady=(4, 8),
        )

        self.regal_tree = ttk.Treeview(recipe_frame, columns=("slot", "count"), show="headings", height=8)
        self.regal_tree.heading("slot", text="Posição")
        self.regal_tree.heading("count", text="Disponível")
        self.regal_tree.pack(fill="x")
        self.regal_summary_var = tk.StringVar(value="")
        ttk.Label(recipe_frame, textvariable=self.regal_summary_var, wraplength=600, justify="left").pack(
            anchor="w", pady=(4, 0),
        )

    def _build_quality_tab(self, parent):
        currency_frame = ttk.LabelFrame(
            parent, text="Receita de qualidade (item isolado >=20% ou combinado >=40%)", padding=8,
        )
        currency_frame.pack(fill="both", expand=True, padx=4, pady=4)
        ttk.Label(
            currency_frame,
            text=(
                "Não exige raridade específica (verificado ao vivo contra fontes atuais -- ver "
                "vendor_recipes.py). Itens corrompidos nunca entram."
            ),
            wraplength=600, justify="left",
        ).pack(anchor="w", pady=(0, 4))
        self.quality_tree = ttk.Treeview(
            currency_frame, columns=("category", "currency", "single", "pool", "batches"), show="headings", height=6,
        )
        for col, text, width in [
            ("category", "Categoria", 130), ("currency", "Moeda", 150),
            ("single", "Itens isolados (>=20%)", 140), ("pool", "No monte (<20%)", 110),
            ("batches", "Lotes combináveis (>=40%)", 150),
        ]:
            self.quality_tree.heading(col, text=text)
            self.quality_tree.column(col, width=width, anchor="w")
        self.quality_tree.pack(fill="x", pady=(0, 4))

        self.quality_detail_list = tk.Listbox(currency_frame, height=8)
        ttk.Label(currency_frame, text="Itens isolados elegíveis agora:").pack(anchor="w")
        self.quality_detail_list.pack(fill="both", expand=True)

        flask_frame = ttk.LabelFrame(parent, text="Upgrade de tier de frasco (3 do mesmo tipo -> próximo tier)", padding=8)
        flask_frame.pack(fill="both", expand=True, padx=4, pady=4)
        self.flask_tree = ttk.Treeview(
            flask_frame, columns=("base", "next", "count", "upgrades"), show="headings", height=8,
        )
        for col, text, width in [
            ("base", "Frasco atual", 170), ("next", "Vira", 170),
            ("count", "Quantidade", 90), ("upgrades", "Upgrades possíveis", 130),
        ]:
            self.flask_tree.heading(col, text=text)
            self.flask_tree.column(col, width=width, anchor="w")
        self.flask_tree.pack(fill="both", expand=True)

    def _build_low_value_tab(self, parent):
        low_value_frame = ttk.Frame(parent, padding=8)
        low_value_frame.pack(fill="both", expand=True)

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

        self._refresh_quality_currency()
        self._refresh_flask_upgrades()

        for row in self.low_value_tree.get_children():
            self.low_value_tree.delete(row)
        for item in vr.flag_low_value_items(self.conn, threshold_chaos=threshold):
            name = item.get("item_name") or item.get("base_name") or "(sem nome)"
            self.low_value_tree.insert(
                "", "end", values=(item["id"], name, item.get("category") or "", f"{item['price_chaos']:.2f}"),
            )

    def _refresh_quality_currency(self):
        for row in self.quality_tree.get_children():
            self.quality_tree.delete(row)
        self.quality_detail_list.delete(0, "end")
        candidates = vr.find_quality_currency_candidates(self.conn)
        for category, data in candidates.items():
            self.quality_tree.insert(
                "", "end",
                values=(
                    _QUALITY_CATEGORY_LABELS.get(category, category), data["currency"],
                    len(data["individually_eligible"]), data["combinable_pool_size"], len(data["combinable_batches"]),
                ),
            )
            for item in data["individually_eligible"]:
                name = item.get("item_name") or item.get("base_name") or "(sem nome)"
                self.quality_detail_list.insert(
                    "end",
                    f"[{_QUALITY_CATEGORY_LABELS.get(category, category)}] {name} "
                    f"({item['quality']}% qualidade) -> {data['currency']}",
                )
            for batch in data["combinable_batches"]:
                total = sum(entry["quality"] for entry in batch)
                names = ", ".join(entry.get("item_name") or entry.get("base_name") or "(sem nome)" for entry in batch)
                self.quality_detail_list.insert(
                    "end",
                    f"[{_QUALITY_CATEGORY_LABELS.get(category, category)}] lote de {len(batch)} "
                    f"itens somando {total}% -> {data['currency']} ({names})",
                )

    def _refresh_flask_upgrades(self):
        for row in self.flask_tree.get_children():
            self.flask_tree.delete(row)
        for entry in vr.find_flask_tier_upgrades(self.conn):
            self.flask_tree.insert(
                "", "end",
                values=(entry["base_name"], entry["next_tier"], entry["count"], entry["upgrades_possible"]),
            )

    def _fill_tree(self, tree: ttk.Treeview, result: dict):
        for row in tree.get_children():
            tree.delete(row)
        for slot, count in result["slot_counts"].items():
            tree.insert("", "end", values=(_SLOT_LABELS.get(slot, slot), count))
