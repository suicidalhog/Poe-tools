"""Tkinter window: review possible duplicate items across screenshots/imports.

Entirely local/offline -- reads only what's already in the database (no
network calls, no OCR re-run). See ``core.find_item_duplicate_groups``'s
docstring for exactly what counts as a "possible duplicate" here (Unique
and Rare items only, matched by name/base/item level) and why -- this is
a **review aid**, never an automatic merge: nothing is deleted unless
the user explicitly selects a record and clicks "Excluir registro
selecionado".
"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from core import connect_database, delete_record, find_item_duplicate_groups


class DuplicateGroupsWindow(tk.Toplevel):
    def __init__(self, master, db_path):
        super().__init__(master)
        self.db_path = db_path
        self.conn = connect_database(db_path)
        self.title("Possíveis duplicatas de item entre screenshots")
        self.geometry("720x520")
        self._build()
        self.refresh()

    def destroy(self):
        self.conn.close()
        super().destroy()

    def _build(self):
        banner = ttk.Label(
            self,
            text=(
                "Agrupa Únicos e Raros com o mesmo nome/base/nível de item vistos em mais de um "
                "registro -- provavelmente o mesmo item físico fotografado ou importado mais de uma vez. "
                "Normal, Mágico, Moeda, Gema, Carta de divinação e Mapa nunca entram aqui: ter vários do "
                "mesmo tipo é normal. Isto só sugere candidatos -- nada é apagado sem você selecionar e "
                "clicar em \"Excluir registro selecionado\"."
            ),
            wraplength=680, justify="left", padding=8,
        )
        banner.pack(fill="x")

        button_frame = ttk.Frame(self, padding=(8, 0))
        button_frame.pack(fill="x")
        ttk.Button(button_frame, text="Atualizar", command=self.refresh).pack(side="left", padx=4)
        ttk.Button(
            button_frame, text="Excluir registro selecionado", command=self._delete_selected,
        ).pack(side="left", padx=4)

        self.status_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.status_var, padding=(8, 4)).pack(fill="x")

        self.tree = ttk.Treeview(
            self, columns=("detail",), show="tree headings", selectmode="browse",
        )
        self.tree.heading("#0", text="Grupo / registro")
        self.tree.heading("detail", text="Detalhe")
        self.tree.column("#0", width=280, anchor="w")
        self.tree.column("detail", width=400, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=8, pady=(4, 8))

    def refresh(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        groups = find_item_duplicate_groups(self.conn)
        if not groups:
            self.status_var.set("Nenhuma possível duplicata encontrada no catálogo atual.")
            return
        self.status_var.set(f"{len(groups)} grupo(s) de possível duplicata encontrado(s).")
        for group in groups:
            name = group["item_name"] or group["base_name"] or "(sem nome)"
            ilvl = group["item_level"] if group["item_level"] is not None else "?"
            group_label = f"{group['rarity']}: {name}"
            group_detail = f"{group['base_name'] or ''} -- ilvl {ilvl} -- {len(group['members'])} registros"
            group_node = self.tree.insert("", "end", text=group_label, values=(group_detail,), open=True)
            for member in group["members"]:
                member_label = f"#{member['id']}"
                member_detail = (
                    f"{member['source_tab'] or '(sem aba)'} -- {member['imported_at'] or '?'} -- {member['path']}"
                )
                self.tree.insert(
                    group_node, "end", text=member_label, values=(member_detail,),
                    tags=("member",), iid=f"record-{member['id']}",
                )

    def _delete_selected(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Nada selecionado", "Selecione um registro (não um grupo inteiro) para excluir.")
            return
        iid = selection[0]
        if not iid.startswith("record-"):
            messagebox.showinfo(
                "Selecione um registro", "Selecione uma linha de registro (não o grupo) para excluir.",
            )
            return
        record_id = int(iid.removeprefix("record-"))
        if not messagebox.askyesno(
            "Confirmar exclusão",
            f"Excluir o registro #{record_id} do catálogo? O arquivo original na sua pasta não é apagado.",
        ):
            return
        deleted = delete_record(self.conn, record_id)
        if not deleted:
            messagebox.showwarning("Não encontrado", f"Registro #{record_id} não existe mais (já foi excluído?).")
        self.refresh()
