"""Tkinter desktop interface for PoE Standard Inventory Auditor."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from datetime import datetime, timezone
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from core import (
    connect_database, default_database_path, export_csv, ingest_paths, load_known_uniques,
    load_legacy_signatures, load_ocr_region, set_legacy_status,
)
from icon_tagging_window import IconTaggingWindow
from craft_suggestion_window import CraftSuggestionWindow
from currency_converter_window import CurrencyConverterWindow
from ggg_sync_window import GggSyncWindow
from vendor_recipes_window import VendorRecipesWindow
from pob_import_window import PobImportWindow
from duplicate_groups_window import DuplicateGroupsWindow
from ocr_region_window import OcrRegionWindow
import price_lookup

CATEGORY_LABELS = {
    "currency": "Moeda", "fragment": "Fragmento", "divination_card": "Carta de divinação",
    "map": "Mapa", "gem": "Gema", "quest_item": "Item de missão",
    "unique_known": "Único catalogado", "unique_unknown": "Único (não catalogado)",
    "rare": "Raro", "magic": "Mágico", "normal": "Normal", "uncategorized": "Sem categoria",
}

LEGACY_STATUS_LABELS = {
    "not_evaluated": "Não avaliado", "legacy": "Legacy confirmado", "confirmed_current": "Atual confirmado",
}

DB_PATH = default_database_path()

_PRICE_STATUS_LABELS = {
    None: "", "sem_nome": "(sem nome extraído)", "tipo_nao_mapeado": "(tipo não suportado)",
    "nao_encontrado": "(não encontrado no mercado)",
}


def _format_price(status: str | None, chaos_value: float | None, divine_value: float | None) -> str:
    if status != "ok":
        return _PRICE_STATUS_LABELS.get(status, status or "")
    if divine_value:
        return f"{divine_value:.1f} div (~{chaos_value:,.0f} c)"
    if chaos_value is not None:
        return f"{chaos_value:,.0f} c"
    return ""


class AuditorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("PoE Standard Inventory Auditor")
        self.root.geometry("1080x640")
        self.conn = connect_database(DB_PATH)
        self.status = tk.StringVar(value=f"Banco local: {DB_PATH}")
        self.known_uniques = None
        self.known_uniques_path = None
        self.legacy_signatures = None
        self.legacy_signatures_path = None
        self._progress_queue: "queue.Queue[tuple]" = queue.Queue()
        self._import_thread: threading.Thread | None = None
        self._build()
        self.refresh()

    def _build(self):
        toolbar = ttk.Frame(self.root, padding=10)
        toolbar.pack(fill="x")
        self.import_files_btn = ttk.Button(toolbar, text="Importar imagens / TXT", command=self.import_files)
        self.import_files_btn.pack(side="left", padx=4)
        self.import_folder_btn = ttk.Button(toolbar, text="Importar pasta (= 1 aba)", command=self.import_folder)
        self.import_folder_btn.pack(side="left", padx=4)
        ttk.Button(toolbar, text="Exportar CSV", command=self.export).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Atualizar", command=self.refresh).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Catálogo de únicos (opcional)", command=self.pick_known_uniques).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Catálogo de itens legacy (opcional)", command=self.pick_legacy_signatures).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Reconhecimento visual de ícones", command=self.open_icon_tagging).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Região de OCR", command=self.open_ocr_region).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Consultar preço (poe.ninja)", command=self.lookup_price_selected).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Sugestão de craft (RePoE)", command=self.open_craft_suggestion).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Conversor de moeda (poe.ninja)", command=self.open_currency_converter).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Conectar conta PoE (API oficial)", command=self.open_ggg_sync).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Receitas de vendor / baixo valor", command=self.open_vendor_recipes).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Importar build (Path of Building)", command=self.open_pob_import).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Possíveis duplicatas de item", command=self.open_duplicate_groups).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Marcar selecionados: legacy", command=lambda: self.mark_legacy_selected("legacy")).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Marcar selecionados: atual", command=lambda: self.mark_legacy_selected("confirmed_current")).pack(side="left", padx=4)

        self.ocr_enabled = tk.BooleanVar(value=True)
        ttk.Checkbutton(toolbar, text="Tentar OCR (opcional)", variable=self.ocr_enabled).pack(side="right", padx=4)
        ttk.Label(toolbar, text="Liga:").pack(side="right", padx=(8, 2))
        self.league_var = tk.StringVar(value=price_lookup.DEFAULT_LEAGUE)
        ttk.Entry(toolbar, textvariable=self.league_var, width=10).pack(side="right")

        progress_frame = ttk.Frame(self.root, padding=(10, 0))
        progress_frame.pack(fill="x")
        self.progress = ttk.Progressbar(progress_frame, mode="determinate")
        self.progress.pack(fill="x", padx=0, pady=(0, 6))

        columns = (
            "id", "kind", "filename", "source_tab", "rarity", "item_name", "base_name",
            "category", "price",
            "duplicate", "visual_duplicate", "ocr_status", "ocr_confidence", "known_unique",
            "legacy_match", "legacy_status",
        )
        self.table = ttk.Treeview(self.root, columns=columns, show="headings")
        headings = {
            "id": "ID", "kind": "Tipo", "filename": "Arquivo", "source_tab": "Aba/origem",
            "rarity": "Raridade", "item_name": "Nome extraído", "base_name": "Base / classe",
            "category": "Categoria", "price": "Preço estimado (poe.ninja)",
            "duplicate": "Duplicata exata", "visual_duplicate": "Possível duplicata visual",
            "ocr_status": "OCR", "ocr_confidence": "Confiança OCR", "known_unique": "Único reconhecido",
            "legacy_match": "Possível legacy (padrão batido)", "legacy_status": "Status legacy",
        }
        widths = {
            "id": 50, "kind": 80, "filename": 170, "source_tab": 110, "rarity": 80,
            "item_name": 150, "base_name": 130, "category": 130, "price": 170,
            "duplicate": 100, "visual_duplicate": 150,
            "ocr_status": 110, "ocr_confidence": 100, "known_unique": 130,
            "legacy_match": 170, "legacy_status": 120,
        }
        for col in columns:
            self.table.heading(col, text=headings[col])
            self.table.column(col, width=widths[col], anchor="w")
        self.table.pack(fill="both", expand=True, padx=10, pady=6)

        ttk.Label(self.root, textvariable=self.status, padding=8).pack(fill="x")

    def pick_known_uniques(self):
        path = filedialog.askopenfilename(
            title="Selecione o catálogo de únicos (JSON opcional, fornecido por você)",
            filetypes=[("JSON", "*.json"), ("Todos os arquivos", "*.*")],
        )
        if not path:
            return
        try:
            self.known_uniques = load_known_uniques(path)
            self.known_uniques_path = path
            messagebox.showinfo(
                "Catálogo carregado",
                f"{len(self.known_uniques)} nomes carregados de {Path(path).name}.",
            )
        except Exception as exc:
            messagebox.showerror("Falha ao carregar catálogo", str(exc))

    def pick_legacy_signatures(self):
        path = filedialog.askopenfilename(
            title="Selecione o catálogo de itens legacy (JSON opcional, fornecido por você)",
            filetypes=[("JSON", "*.json"), ("Todos os arquivos", "*.*")],
        )
        if not path:
            return
        try:
            self.legacy_signatures = load_legacy_signatures(path)
            self.legacy_signatures_path = path
            messagebox.showinfo(
                "Catálogo carregado",
                f"{len(self.legacy_signatures)} único(s) com padrão legacy carregado(s) de {Path(path).name}.\n\n"
                "Isso só sinaliza uma possível correspondência na tabela (coluna \"Possível legacy\") -- "
                "o status legacy de cada item continua manual (botões \"Marcar selecionados\").",
            )
        except Exception as exc:
            messagebox.showerror("Falha ao carregar catálogo", str(exc))

    def mark_legacy_selected(self, status: str):
        selection = self.table.selection()
        if not selection:
            messagebox.showwarning(
                "Nenhum item selecionado", "Selecione uma ou mais linhas na tabela antes de marcar o status legacy.",
            )
            return
        ids = [int(self.table.item(item, "values")[0]) for item in selection]
        for record_id in ids:
            set_legacy_status(self.conn, record_id, status)
        self.refresh()

    def import_files(self):
        files = filedialog.askopenfilenames(
            title="Selecione screenshots e arquivos TXT",
            filetypes=[("Imagens e textos", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.txt"),
                       ("Todos os arquivos", "*.*")]
        )
        if files:
            self._ingest(files)

    def import_folder(self):
        folder = filedialog.askdirectory(
            title="Selecione a pasta de uma aba (nome da pasta = nome da aba no relatório)"
        )
        if folder:
            self._ingest([folder])

    def _set_import_buttons_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        self.import_files_btn.configure(state=state)
        self.import_folder_btn.configure(state=state)

    def _ingest(self, paths):
        if self._import_thread and self._import_thread.is_alive():
            messagebox.showwarning("Importação em andamento", "Aguarde a importação atual terminar.")
            return

        use_ocr = self.ocr_enabled.get()
        known_uniques = self.known_uniques
        legacy_signatures = self.legacy_signatures
        self._set_import_buttons_enabled(False)
        self.progress.configure(value=0, maximum=100)
        self.status.set("Importando... isso pode levar alguns minutos para lotes grandes.")

        def progress_callback(done, total, current_path):
            self._progress_queue.put(("progress", done, total, current_path))

        def worker():
            # A dedicated connection for this thread: sqlite3 connections
            # created on one thread cannot be used from another by default,
            # and the GUI thread keeps using self.conn to read/export
            # concurrently while this import runs.
            try:
                worker_conn = connect_database(DB_PATH)
                try:
                    ocr_region = load_ocr_region(worker_conn) if use_ocr else None
                    results = ingest_paths(
                        worker_conn, paths, use_ocr=use_ocr, known_uniques=known_uniques,
                        legacy_signatures=legacy_signatures,
                        progress_callback=progress_callback, ocr_region=ocr_region,
                    )
                finally:
                    worker_conn.close()
                self._progress_queue.put(("done", results, None, None))
            except Exception as exc:  # surface the error on the UI thread instead of crashing the worker silently
                self._progress_queue.put(("error", str(exc), None, None))

        self._import_thread = threading.Thread(target=worker, daemon=True)
        self._import_thread.start()
        self.root.after(80, self._poll_progress)

    def _poll_progress(self):
        drained_done = False
        try:
            while True:
                kind, a, b, c = self._progress_queue.get_nowait()
                if kind == "progress":
                    done, total = a, b
                    self.progress.configure(maximum=max(total, 1), value=done)
                    self.status.set(f"Importando {done}/{total}: {Path(c).name}")
                elif kind == "done":
                    results = a
                    duplicates = sum(1 for item in results if item["duplicate"])
                    self.status.set(
                        f"Processados: {len(results)} | Duplicatas exatas: {duplicates} | Banco: {DB_PATH}"
                    )
                    self._set_import_buttons_enabled(True)
                    self.refresh()
                    messagebox.showinfo(
                        "Importação concluída",
                        f"Registros processados: {len(results)}\nDuplicatas exatas identificadas: {duplicates}\n"
                        "Duplicatas visuais (se houver) ficam marcadas na tabela como sugestão, não são removidas.",
                    )
                    drained_done = True
                elif kind == "error":
                    self._set_import_buttons_enabled(True)
                    self.status.set(f"Banco local: {DB_PATH}")
                    messagebox.showerror("Falha na importação", a)
                    drained_done = True
        except queue.Empty:
            pass
        if not drained_done and self._import_thread and self._import_thread.is_alive():
            self.root.after(80, self._poll_progress)

    def refresh(self):
        for item in self.table.get_children():
            self.table.delete(item)
        rows = self.conn.execute("""
            SELECT id, kind, filename, source_tab, rarity, item_name, base_name, category,
                   duplicate_of, visual_duplicate_of, visual_duplicate_distance,
                   ocr_status, ocr_confidence, known_unique_match,
                   legacy_signature_match, legacy_status,
                   price_chaos, price_divine, price_status
            FROM records ORDER BY id DESC
        """).fetchall()
        for row in rows:
            visual_dup = (
                f"sim ({row['visual_duplicate_of']}, dist={row['visual_duplicate_distance']})"
                if row["visual_duplicate_of"] else "não"
            )
            self.table.insert("", "end", values=(
                row["id"], row["kind"], row["filename"], row["source_tab"] or "",
                row["rarity"] or "", row["item_name"] or "", row["base_name"] or "",
                CATEGORY_LABELS.get(row["category"], row["category"] or ""),
                _format_price(row["price_status"], row["price_chaos"], row["price_divine"]),
                f"sim ({row['duplicate_of']})" if row["duplicate_of"] else "não",
                visual_dup,
                row["ocr_status"] or "", row["ocr_confidence"] or "",
                row["known_unique_match"] or "",
                row["legacy_signature_match"] or "",
                LEGACY_STATUS_LABELS.get(row["legacy_status"], row["legacy_status"] or ""),
            ))
        self.status.set(f"{len(rows)} registros | Banco local: {DB_PATH}")

    def lookup_price_selected(self):
        selection = self.table.selection()
        if not selection:
            messagebox.showwarning(
                "Nenhum item selecionado", "Selecione uma ou mais linhas na tabela antes de consultar o preço.",
            )
            return
        ids = [int(self.table.item(item, "values")[0]) for item in selection]
        league = self.league_var.get().strip() or price_lookup.DEFAULT_LEAGUE
        counts = {"ok": 0, "nao_encontrado": 0, "tipo_nao_mapeado": 0, "sem_nome": 0}
        for record_id in ids:
            row = self.conn.execute(
                "SELECT rarity, item_name, item_class FROM records WHERE id=?", (record_id,)
            ).fetchone()
            if row is None:
                continue
            try:
                result = price_lookup.suggest_price(
                    self.conn, rarity=row["rarity"], item_name=row["item_name"],
                    item_class=row["item_class"], league=league,
                )
            except Exception as exc:
                messagebox.showerror("Falha ao consultar preço", str(exc))
                return
            counts[result["status"]] = counts.get(result["status"], 0) + 1
            self.conn.execute(
                """
                UPDATE records SET price_status=?, price_chaos=?, price_divine=?, price_checked_at=?
                WHERE id=?
                """,
                (
                    result["status"], result.get("chaos_value"), result.get("divine_value"),
                    datetime.now(timezone.utc).isoformat(),
                    record_id,
                ),
            )
        self.conn.commit()
        self.refresh()
        messagebox.showinfo(
            "Consulta de preço concluída",
            f"Liga: {league}\n"
            f"Encontrados: {counts['ok']}\n"
            f"Não encontrados no mercado: {counts['nao_encontrado']}\n"
            f"Tipo ainda não suportado: {counts['tipo_nao_mapeado']}\n"
            f"Sem nome extraído: {counts['sem_nome']}\n\n"
            "Preço estimado a partir de dados públicos do poe.ninja; nunca é garantia de venda.",
        )

    def open_craft_suggestion(self):
        selection = self.table.selection()
        if len(selection) != 1:
            messagebox.showwarning(
                "Selecione exatamente um item",
                "Selecione uma única linha na tabela (a base do item) antes de pedir sugestão de craft.",
            )
            return
        record_id = int(self.table.item(selection[0], "values")[0])
        row = self.conn.execute(
            "SELECT base_name, item_level FROM records WHERE id=?", (record_id,)
        ).fetchone()
        base_name = row["base_name"] if row else None
        item_level = row["item_level"] if row else None
        if not base_name:
            messagebox.showinfo(
                "Sem base extraída",
                "Este registro não tem uma base de item extraída do texto (base_name vazio).",
            )
            return
        CraftSuggestionWindow(self.root, DB_PATH, base_name, item_level)

    def open_currency_converter(self):
        CurrencyConverterWindow(self.root, DB_PATH)

    def open_ggg_sync(self):
        GggSyncWindow(self.root, DB_PATH)

    def open_vendor_recipes(self):
        VendorRecipesWindow(self.root, DB_PATH)

    def open_pob_import(self):
        PobImportWindow(self.root, DB_PATH)

    def open_duplicate_groups(self):
        DuplicateGroupsWindow(self.root, DB_PATH)

    def open_icon_tagging(self):
        rows = self.conn.execute("SELECT 1 FROM records WHERE kind='image' LIMIT 1").fetchone()
        if not rows:
            messagebox.showinfo(
                "Nenhuma screenshot importada",
                "Importe ao menos uma screenshot (pasta ou arquivo) antes de abrir o reconhecimento de ícones.",
            )
            return
        IconTaggingWindow(self.root, self.conn)

    def open_ocr_region(self):
        rows = self.conn.execute("SELECT 1 FROM records WHERE kind='image' LIMIT 1").fetchone()
        if not rows:
            messagebox.showinfo(
                "Nenhuma screenshot importada",
                "Importe ao menos uma screenshot antes de configurar a região de OCR.",
            )
            return
        OcrRegionWindow(self.root, self.conn)

    def export(self):
        destination = filedialog.asksaveasfilename(
            title="Salvar inventário CSV", defaultextension=".csv",
            filetypes=[("CSV", "*.csv")], initialfile="poe_standard_inventory.csv"
        )
        if destination:
            count = export_csv(self.conn, destination)
            messagebox.showinfo("Exportação concluída", f"{count} registros exportados.")

    def close(self):
        if self._import_thread and self._import_thread.is_alive():
            # The worker is a daemon thread: closing now would kill it
            # mid-batch. Files already processed are safe (each record is
            # committed individually, not batched at the end), but
            # anything still queued in this import would simply never be
            # imported, with no further warning once the window is gone.
            proceed = messagebox.askyesno(
                "Importação em andamento",
                "Uma importação ainda está em andamento. Fechar agora deixa os arquivos "
                "restantes desse lote sem importar (o que já foi processado permanece salvo).\n\n"
                "Fechar mesmo assim?",
            )
            if not proceed:
                return
        self.conn.close()
        self.root.destroy()


def main():
    root = tk.Tk()
    app = AuditorApp(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()


if __name__ == "__main__":
    main()
