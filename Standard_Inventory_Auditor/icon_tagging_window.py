"""Tkinter window for detecting and labeling item icons in a stash screenshot.

This is the user-facing half of ``icon_recognition.py``: it lets the
user pick an already-imported screenshot, split it into a grid, and
label whichever icons the catalog doesn't recognize yet. Every label
comes from the user typing it in -- nothing here looks anything up or
guesses an item's identity.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

import icon_recognition as ir

GRID_PRESET_LABELS = {
    "Normal (12x12)": (12, 12),
    "Quad (24x24)": (24, 24),
    "Personalizado": None,
}


class IconTaggingWindow(tk.Toplevel):
    def __init__(self, master, conn):
        super().__init__(master)
        self.conn = conn
        self.title("Reconhecimento visual de ícones (catálogo próprio)")
        self.geometry("780x640")
        self.current_record_id: int | None = None
        self._current_photo = None  # keep a reference so Tk doesn't garbage-collect it
        self._panel_preview_photo = None
        self.detected_bounds: tuple[int, int, int, int] | None = None
        self._build()
        self._load_image_records()

    def _build(self):
        info = (
            "Selecione uma screenshot já importada, escolha o layout e detecte os "
            "ícones. Se a screenshot for a janela inteira (não recortada rente à "
            "grade do stash), use \"Detectar painel automaticamente\" primeiro -- é "
            "uma sugestão de recorte calculada a partir dos próprios pixels da "
            "imagem (procurando o padrão repetido das linhas da grade), nunca um "
            "palpite; confira a prévia antes de usar, e recorte manualmente a "
            "screenshot se a detecção não for confiável. Só os ícones que você "
            "mesmo rotular abaixo entram no catálogo -- nada é baixado ou adivinhado."
        )
        ttk.Label(self, text=info, wraplength=740, justify="left", padding=8).pack(fill="x")

        top = ttk.Frame(self, padding=(8, 0))
        top.pack(fill="x")
        ttk.Label(top, text="Screenshot importada:").pack(side="left")
        self.record_var = tk.StringVar()
        self.record_combo = ttk.Combobox(top, textvariable=self.record_var, state="readonly", width=50)
        self.record_combo.pack(side="left", padx=6)
        self.record_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_record_selected())

        ttk.Label(top, text="Layout:").pack(side="left", padx=(12, 0))
        self.preset_var = tk.StringVar(value="Normal (12x12)")
        preset_combo = ttk.Combobox(
            top, textvariable=self.preset_var, state="readonly",
            values=list(GRID_PRESET_LABELS.keys()), width=16,
        )
        preset_combo.pack(side="left", padx=6)
        preset_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_layout_changed())

        self.rows_var = tk.IntVar(value=12)
        self.cols_var = tk.IntVar(value=12)
        self.rows_spin = ttk.Spinbox(top, from_=1, to=64, textvariable=self.rows_var, width=4)
        self.cols_spin = ttk.Spinbox(top, from_=1, to=64, textvariable=self.cols_var, width=4)

        panel_row = ttk.Frame(self, padding=(8, 4))
        panel_row.pack(fill="x")
        ttk.Button(
            panel_row, text="Detectar painel automaticamente", command=self.auto_detect_panel,
        ).pack(side="left")
        ttk.Button(
            panel_row, text="Usar a imagem inteira (sem detecção)", command=self.clear_detected_panel,
        ).pack(side="left", padx=(6, 0))
        self.panel_preview_label = ttk.Label(panel_row, text="")
        self.panel_preview_label.pack(side="left", padx=(12, 0))

        self.detection_status_var = tk.StringVar(
            value="Nenhum recorte automático aplicado -- a screenshot inteira será tratada como a grade."
        )
        ttk.Label(
            self, textvariable=self.detection_status_var, padding=(8, 0), wraplength=740, justify="left",
        ).pack(fill="x")

        ttk.Button(self, text="Detectar ícones nesta screenshot", command=self.detect).pack(pady=6)

        self.summary_var = tk.StringVar(value="Nenhuma detecção ainda.")
        ttk.Label(self, textvariable=self.summary_var, padding=(8, 0)).pack(fill="x")

        body = ttk.Frame(self, padding=8)
        body.pack(fill="both", expand=True)

        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)
        ttk.Label(left, text="Ícones ainda não catalogados nesta screenshot:").pack(anchor="w")
        self.unmatched_list = tk.Listbox(left, height=18)
        self.unmatched_list.pack(fill="both", expand=True)
        self.unmatched_list.bind("<<ListboxSelect>>", lambda _e: self._on_unmatched_selected())
        self._unmatched_rows: list = []

        right = ttk.Frame(body, padding=(12, 0))
        right.pack(side="left", fill="y")
        self.preview_label = ttk.Label(right, text="(selecione um ícone à esquerda)")
        self.preview_label.pack(pady=(0, 8))

        form = ttk.Frame(right)
        form.pack(fill="x")
        ttk.Label(form, text="Nome do item:").grid(row=0, column=0, sticky="w")
        self.name_entry = ttk.Entry(form, width=28)
        self.name_entry.grid(row=0, column=1, pady=2)
        ttk.Label(form, text="Base/classe:").grid(row=1, column=0, sticky="w")
        self.base_entry = ttk.Entry(form, width=28)
        self.base_entry.grid(row=1, column=1, pady=2)
        ttk.Label(form, text="Raridade:").grid(row=2, column=0, sticky="w")
        self.rarity_var = tk.StringVar(value="Unique")
        ttk.Combobox(
            form, textvariable=self.rarity_var, state="readonly", width=25,
            values=["Normal", "Magic", "Rare", "Unique", "Gem", "Currency", "Divination Card"],
        ).grid(row=2, column=1, pady=2)

        ttk.Button(right, text="Salvar no catálogo", command=self.save_label).pack(pady=10, fill="x")

        ttk.Label(
            right,
            text="Salvar aplica o rótulo a este ícone e a qualquer outro já detectado\n"
                 "que seja visualmente parecido o suficiente, nesta e em futuras screenshots.",
            wraplength=260, justify="left", foreground="#555",
        ).pack()

        self._update_custom_visibility()

    def _update_custom_visibility(self):
        if GRID_PRESET_LABELS[self.preset_var.get()] is None:
            self.rows_spin.pack(side="left", padx=(6, 2))
            self.cols_spin.pack(side="left", padx=2)
        else:
            self.rows_spin.pack_forget()
            self.cols_spin.pack_forget()

    def _on_layout_changed(self):
        self._update_custom_visibility()
        # A previously detected crop was computed for the old rows/cols
        # (the cell-size estimate depends on how many cells the panel is
        # assumed to contain) -- keeping it around after the layout
        # changes would silently apply a stale, possibly wrong, region.
        self.clear_detected_panel()

    def _grid_dimensions(self) -> tuple[int, int]:
        preset = GRID_PRESET_LABELS[self.preset_var.get()]
        if preset is not None:
            return preset
        return int(self.rows_var.get()), int(self.cols_var.get())

    def _load_image_records(self):
        rows = self.conn.execute(
            "SELECT id, filename, source_tab, path FROM records WHERE kind='image' ORDER BY id DESC"
        ).fetchall()
        self._image_records = rows
        labels = [
            f"#{row['id']} — {row['filename']}" + (f" ({row['source_tab']})" if row["source_tab"] else "")
            for row in rows
        ]
        self.record_combo.configure(values=labels)
        if labels:
            self.record_combo.current(0)
            self._on_record_selected()

    def _on_record_selected(self):
        index = self.record_combo.current()
        if index < 0 or index >= len(self._image_records):
            return
        self.current_record_id = int(self._image_records[index]["id"])
        # A detected crop belongs to the previously selected screenshot;
        # carrying it over to a different image would apply the wrong
        # region without any warning.
        self.clear_detected_panel()
        self._refresh_unmatched()

    def auto_detect_panel(self):
        if self.current_record_id is None:
            messagebox.showwarning("Nenhuma screenshot selecionada", "Importe e selecione uma screenshot primeiro.")
            return
        rows, cols = self._grid_dimensions()
        path = self._current_record_path()
        try:
            from PIL import Image, ImageTk
        except ImportError:
            messagebox.showwarning(
                "Sem Pillow", "A detecção de painel precisa do Pillow instalado (mesma dependência do OCR)."
            )
            return
        try:
            with Image.open(path) as image:
                result = ir.detect_stash_panel_bounds(image, rows=rows, cols=cols)
                if result["bounds"] is None:
                    self.detected_bounds = None
                    self.detection_status_var.set(
                        "Não encontrei um padrão de grade regular nesta imagem -- "
                        "provavelmente ela já está recortada de um jeito que a "
                        "detecção não reconhece, ou não é uma screenshot do stash. "
                        "Recorte manualmente antes de importar, se necessário."
                    )
                    self.panel_preview_label.configure(image="", text="(sem detecção)")
                    return
                self.detected_bounds = tuple(result["bounds"])
                crop = image.crop(self.detected_bounds).copy()
            crop.thumbnail((160, 160))
            self._panel_preview_photo = ImageTk.PhotoImage(crop)
            self.panel_preview_label.configure(image=self._panel_preview_photo, text="")
            confidence_note = (
                "confiança razoável" if result["confident"]
                else "baixa confiança -- confira a prévia ao lado antes de prosseguir"
            )
            self.detection_status_var.set(
                f"Painel detectado em {self.detected_bounds} ({confidence_note}). "
                "Revise a prévia; se o recorte estiver errado, use \"Usar a imagem "
                "inteira\" e recorte a screenshot manualmente antes de importar."
            )
        except Exception as exc:
            messagebox.showerror("Falha ao detectar painel", str(exc))

    def clear_detected_panel(self):
        self.detected_bounds = None
        self._panel_preview_photo = None
        if hasattr(self, "panel_preview_label"):
            self.panel_preview_label.configure(image="", text="")
        if hasattr(self, "detection_status_var"):
            self.detection_status_var.set(
                "Nenhum recorte automático aplicado -- a screenshot inteira será tratada como a grade."
            )

    def detect(self):
        if self.current_record_id is None:
            messagebox.showwarning("Nenhuma screenshot selecionada", "Importe e selecione uma screenshot primeiro.")
            return
        rows, cols = self._grid_dimensions()
        record = next(r for r in self._image_records if int(r["id"]) == self.current_record_id)
        try:
            index = ir.build_icon_catalog_index(self.conn)
            results = ir.detect_icons_in_image(
                self.conn, record_id=self.current_record_id, image_path=record["path"],
                rows=rows, cols=cols, catalog_index=index, bounds=self.detected_bounds,
            )
        except Exception as exc:
            messagebox.showerror("Falha ao detectar ícones", str(exc))
            return
        if not results:
            messagebox.showwarning(
                "Sem Pillow", "A detecção de ícones precisa do Pillow instalado (mesma dependência do OCR)."
            )
            return
        matched = sum(1 for r in results if r["matched_catalog_id"] is not None)
        self.summary_var.set(f"{matched} de {len(results)} ícones já reconhecidos pelo catálogo.")
        self._refresh_unmatched()

    def _refresh_unmatched(self):
        self.unmatched_list.delete(0, "end")
        self._unmatched_rows = []
        if self.current_record_id is None:
            return
        rows = ir.unmatched_icons_for_record(self.conn, self.current_record_id)
        self._unmatched_rows = rows
        for row in rows:
            self.unmatched_list.insert("end", f"linha {row['grid_row']}, coluna {row['grid_col']}")

    def _current_record_path(self):
        record = next(r for r in self._image_records if int(r["id"]) == self.current_record_id)
        return record["path"] if "path" in record.keys() else None

    def _on_unmatched_selected(self):
        selection = self.unmatched_list.curselection()
        if not selection:
            return
        row = self._unmatched_rows[selection[0]]
        rows, cols = self._grid_dimensions()
        try:
            from PIL import ImageTk

            path = self._current_record_path()
            crop = ir.crop_cell(
                path, rows=rows, cols=cols, grid_row=row["grid_row"], grid_col=row["grid_col"],
                bounds=self.detected_bounds,
            )
            display = crop.resize((128, 128))
            self._current_photo = ImageTk.PhotoImage(display)
            self.preview_label.configure(image=self._current_photo, text="")
        except Exception as exc:
            self.preview_label.configure(text=f"(não foi possível mostrar: {exc})", image="")

    def save_label(self):
        selection = self.unmatched_list.curselection()
        if not selection:
            messagebox.showwarning("Nenhum ícone selecionado", "Selecione um ícone não catalogado na lista.")
            return
        row = self._unmatched_rows[selection[0]]
        if not row["phash"]:
            messagebox.showerror("Sem hash", "Este ícone não tem hash calculado (crop vazio ou inválido).")
            return
        name = self.name_entry.get().strip() or None
        base = self.base_entry.get().strip() or None
        if not name:
            messagebox.showwarning("Nome obrigatório", "Informe ao menos o nome do item antes de salvar.")
            return
        ir.add_catalog_entry(
            self.conn, phash=row["phash"], item_name=name, base_name=base,
            rarity=self.rarity_var.get(), source_record_id=row["record_id"],
        )
        self.name_entry.delete(0, "end")
        self.base_entry.delete(0, "end")
        # Re-run matching for this record so the newly labeled icon (and any
        # other already-detected cell that looks the same) is reflected
        # immediately, instead of only on the next detection pass.
        rows, cols = self._grid_dimensions()
        index = ir.build_icon_catalog_index(self.conn)
        results = ir.detect_icons_in_image(
            self.conn, record_id=self.current_record_id,
            image_path=self._current_record_path(), rows=rows, cols=cols, catalog_index=index,
            bounds=self.detected_bounds,
        )
        matched = sum(1 for r in results if r["matched_catalog_id"] is not None)
        self.summary_var.set(f"{matched} de {len(results)} ícones já reconhecidos pelo catálogo.")
        self._refresh_unmatched()
        self.preview_label.configure(text="(selecione um ícone à esquerda)", image="")
