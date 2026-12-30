"""Tkinter desktop interface for PoE Standard Inventory Auditor."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from core import connect_database, default_database_path, export_csv, ingest_paths

DB_PATH = default_database_path()


class AuditorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("PoE Standard Inventory Auditor")
        self.root.geometry("940x600")
        self.conn = connect_database(DB_PATH)
        self.status = tk.StringVar(value=f"Banco local: {DB_PATH}")
        self._build()
        self.refresh()

    def _build(self):
        toolbar = ttk.Frame(self.root, padding=10)
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Importar imagens / TXT", command=self.import_files).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Importar pasta", command=self.import_folder).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Exportar CSV", command=self.export).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Atualizar", command=self.refresh).pack(side="left", padx=4)

        self.ocr_enabled = tk.BooleanVar(value=True)
        ttk.Checkbutton(toolbar, text="Tentar OCR (opcional)", variable=self.ocr_enabled).pack(side="right", padx=4)

        columns = ("id", "kind", "filename", "rarity", "item_name", "base_name", "duplicate", "ocr_status")
        self.table = ttk.Treeview(self.root, columns=columns, show="headings")
        headings = {
            "id": "ID", "kind": "Tipo", "filename": "Arquivo", "rarity": "Raridade",
            "item_name": "Nome extraído", "base_name": "Base / classe",
            "duplicate": "Duplicata", "ocr_status": "OCR"
        }
        widths = {"id": 55, "kind": 90, "filename": 220, "rarity": 90,
                  "item_name": 160, "base_name": 140, "duplicate": 80, "ocr_status": 150}
        for col in columns:
            self.table.heading(col, text=headings[col])
            self.table.column(col, width=widths[col], anchor="w")
        self.table.pack(fill="both", expand=True, padx=10, pady=6)

        ttk.Label(self.root, textvariable=self.status, padding=8).pack(fill="x")

    def import_files(self):
        files = filedialog.askopenfilenames(
            title="Selecione screenshots e arquivos TXT",
            filetypes=[("Imagens e textos", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.txt"),
                       ("Todos os arquivos", "*.*")]
        )
        if files:
            self._ingest(files)

    def import_folder(self):
        folder = filedialog.askdirectory(title="Selecione a pasta com screenshots / TXT")
        if folder:
            self._ingest([folder])

    def _ingest(self, paths):
        try:
            results = ingest_paths(self.conn, paths, use_ocr=self.ocr_enabled.get())
            duplicates = sum(1 for item in results if item["duplicate"])
            self.status.set(f"Processados: {len(results)} | Duplicatas: {duplicates} | Banco: {DB_PATH}")
            self.refresh()
            messagebox.showinfo("Importação concluída",
                                f"Registros processados: {len(results)}\nDuplicatas identificadas: {duplicates}")
        except Exception as exc:
            messagebox.showerror("Falha na importação", str(exc))

    def refresh(self):
        for item in self.table.get_children():
            self.table.delete(item)
        rows = self.conn.execute("""
            SELECT id, kind, filename, rarity, item_name, base_name, duplicate_of, ocr_status
            FROM records ORDER BY id DESC
        """).fetchall()
        for row in rows:
            self.table.insert("", "end", values=(
                row["id"], row["kind"], row["filename"], row["rarity"] or "",
                row["item_name"] or "", row["base_name"] or "",
                f"sim ({row['duplicate_of']})" if row["duplicate_of"] else "não",
                row["ocr_status"] or "",
            ))
        self.status.set(f"{len(rows)} registros | Banco local: {DB_PATH}")

    def export(self):
        destination = filedialog.asksaveasfilename(
            title="Salvar inventário CSV", defaultextension=".csv",
            filetypes=[("CSV", "*.csv")], initialfile="poe_standard_inventory.csv"
        )
        if destination:
            count = export_csv(self.conn, destination)
            messagebox.showinfo("Exportação concluída", f"{count} registros exportados.")

    def close(self):
        self.conn.close()
        self.root.destroy()


def main():
    root = tk.Tk()
    app = AuditorApp(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()


if __name__ == "__main__":
    main()
