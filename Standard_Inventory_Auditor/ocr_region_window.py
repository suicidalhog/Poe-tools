"""Tkinter window for configuring the OCR region (the tooltip crop).

Why this exists: OCR ran on the whole screenshot before this (see
``core._ocr_image``). That mostly reads a lot of item-icon noise with no
real text in it, which dilutes both the recognized text and Tesseract's
own reported confidence on the one thing that actually matters -- the
item tooltip, when one happens to be visible in the screenshot. This
window lets the user draw a rectangle on a reference screenshot (where
the tooltip usually/reliably appears, given how they capture it) and
save it as a region, applied to every image imported from then on.

This is deliberately a saved, reusable rectangle, not a per-image
detection: unlike the stash grid (see ``icon_recognition.py``'s
autocorrelation-based panel detection, which works because the grid is a
genuinely periodic pattern in the pixels), a tooltip has no such fixed
structure to lock onto -- it can appear anywhere, depending on where the
cursor was. What *is* usually true is that one person's own screenshot
habit is consistent from capture to capture (the same monitor resolution,
roughly the same spot they hover before taking the shot), which is what
makes a single saved region worth having. The region is saved as
fractions of the image (not pixels) for exactly that reason -- it still
makes sense if a later screenshot has different pixel dimensions.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

import core

MAX_PREVIEW_WIDTH = 680
MAX_PREVIEW_HEIGHT = 420
_MIN_DRAG_PX = 4


def _drag_to_region(
    x0: float, y0: float, x1: float, y1: float, *,
    display_width: float, display_height: float, min_drag_px: float = _MIN_DRAG_PX,
) -> tuple[float, float, float, float] | None:
    """Convert a mouse-drag rectangle (in displayed-canvas pixel
    coordinates, which may run outside the canvas if the drag did) into a
    region as fractions of the displayed image.

    Returns ``None`` when the drag is too small to be an intentional
    selection (e.g. a stray click) rather than saving a degenerate,
    near-zero-size region, or when the display has no real size yet.
    """
    if display_width <= 0 or display_height <= 0:
        return None
    left, right = sorted((x0, x1))
    top, bottom = sorted((y0, y1))
    left = max(0.0, min(left, display_width))
    right = max(0.0, min(right, display_width))
    top = max(0.0, min(top, display_height))
    bottom = max(0.0, min(bottom, display_height))
    if right - left < min_drag_px or bottom - top < min_drag_px:
        return None
    return (left / display_width, top / display_height, right / display_width, bottom / display_height)


def _format_region_status(region: tuple[float, float, float, float] | None) -> str:
    if region is None:
        return "Nenhuma região selecionada -- OCR vai ler a imagem inteira, como antes."
    left, top, right, bottom = region
    return (
        f"Região selecionada: esquerda {left:.1%}, topo {top:.1%}, "
        f"direita {right:.1%}, baixo {bottom:.1%} (frações da imagem). "
        "Clique \"Testar OCR\" para conferir antes de salvar."
    )


class OcrRegionWindow(tk.Toplevel):
    def __init__(self, master, conn):
        super().__init__(master)
        self.conn = conn
        self.title("Região de OCR (recorte do tooltip)")
        self.geometry("740x700")
        self._photo = None
        self._image_path = None
        self._image_records: list = []
        self._display_size = (0, 0)
        self._rect_id = None
        self._drag_start: tuple[float, float] | None = None
        self.current_region = core.load_ocr_region(conn)
        self._build()
        self._load_image_records()

    def _build(self):
        info = (
            "OCR de uma screenshot inteira lê bastante ruído de ícones sem texto "
            "algum, o que atrapalha tanto o texto reconhecido quanto a confiança "
            "reportada pelo Tesseract no que realmente importa: o tooltip do item. "
            "Selecione abaixo uma screenshot onde o tooltip apareça onde costuma "
            "aparecer nas suas capturas, arraste um retângulo sobre ele na prévia, "
            "teste o OCR nessa região e, se o resultado for bom, salve -- a região "
            "salva passa a ser usada em toda futura importação, até ser trocada ou "
            "removida. Isso não detecta o tooltip sozinho (ele pode aparecer em "
            "qualquer posição, dependendo de onde estava o cursor); funciona quando "
            "o seu próprio jeito de capturar a tela é consistente de uma vez para a "
            "outra."
        )
        ttk.Label(self, text=info, wraplength=700, justify="left", padding=8).pack(fill="x")

        top = ttk.Frame(self, padding=(8, 0))
        top.pack(fill="x")
        ttk.Label(top, text="Screenshot de referência:").pack(side="left")
        self.record_var = tk.StringVar()
        self.record_combo = ttk.Combobox(top, textvariable=self.record_var, state="readonly", width=55)
        self.record_combo.pack(side="left", padx=6)
        self.record_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_record_selected())

        self.canvas = tk.Canvas(self, width=MAX_PREVIEW_WIDTH, height=MAX_PREVIEW_HEIGHT, background="#222222")
        self.canvas.pack(padx=8, pady=8)
        self.canvas.bind("<ButtonPress-1>", self._on_drag_start)
        self.canvas.bind("<B1-Motion>", self._on_drag_move)
        self.canvas.bind("<ButtonRelease-1>", self._on_drag_end)

        self.region_status_var = tk.StringVar(value=_format_region_status(self.current_region))
        ttk.Label(
            self, textvariable=self.region_status_var, padding=(8, 0), wraplength=700, justify="left",
        ).pack(fill="x")

        btn_row = ttk.Frame(self, padding=8)
        btn_row.pack(fill="x")
        ttk.Button(btn_row, text="Testar OCR nesta região", command=self.test_ocr).pack(side="left")
        ttk.Button(btn_row, text="Salvar região", command=self.save_region).pack(side="left", padx=6)
        ttk.Button(
            btn_row, text="Usar imagem inteira (remover região salva)", command=self.clear_region,
        ).pack(side="left")

        ttk.Label(self, text="Resultado do teste de OCR:", padding=(8, 0)).pack(fill="x")
        self.result_text = tk.Text(self, height=10, wrap="word")
        self.result_text.pack(fill="both", expand=True, padx=8, pady=(0, 8))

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

    def _current_record_path(self):
        if self._image_path is not None:
            return self._image_path
        return None

    def _on_record_selected(self):
        index = self.record_combo.current()
        if index < 0 or index >= len(self._image_records):
            return
        record = self._image_records[index]
        self._image_path = record["path"] if "path" in record.keys() else None
        self._render_preview()

    def _render_preview(self):
        if self._image_path is None:
            return
        try:
            from PIL import Image, ImageTk
        except ImportError:
            messagebox.showwarning(
                "Sem Pillow", "A prévia de imagem precisa do Pillow instalado (mesma dependência do OCR)."
            )
            return
        try:
            with Image.open(self._image_path) as image:
                width, height = image.size
                scale = min(MAX_PREVIEW_WIDTH / width, MAX_PREVIEW_HEIGHT / height, 1.0)
                disp_w, disp_h = max(1, round(width * scale)), max(1, round(height * scale))
                display_image = image.resize((disp_w, disp_h))
        except Exception as exc:
            messagebox.showerror("Falha ao abrir screenshot", str(exc))
            return
        self._display_size = (disp_w, disp_h)
        self._photo = ImageTk.PhotoImage(display_image)
        self.canvas.configure(width=disp_w, height=disp_h)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self._photo)
        self._rect_id = None
        if self.current_region is not None:
            self._draw_region_rect()

    def _draw_region_rect(self):
        if self.current_region is None:
            return
        disp_w, disp_h = self._display_size
        left, top, right, bottom = self.current_region
        if self._rect_id is not None:
            self.canvas.delete(self._rect_id)
        self._rect_id = self.canvas.create_rectangle(
            left * disp_w, top * disp_h, right * disp_w, bottom * disp_h, outline="#ff5050", width=2,
        )

    def _on_drag_start(self, event):
        self._drag_start = (event.x, event.y)
        if self._rect_id is not None:
            self.canvas.delete(self._rect_id)
            self._rect_id = None

    def _on_drag_move(self, event):
        if self._drag_start is None:
            return
        x0, y0 = self._drag_start
        if self._rect_id is None:
            self._rect_id = self.canvas.create_rectangle(x0, y0, event.x, event.y, outline="#ff5050", width=2)
        else:
            self.canvas.coords(self._rect_id, x0, y0, event.x, event.y)

    def _on_drag_end(self, event):
        if self._drag_start is None:
            return
        x0, y0 = self._drag_start
        self._drag_start = None
        disp_w, disp_h = self._display_size
        region = _drag_to_region(x0, y0, event.x, event.y, display_width=disp_w, display_height=disp_h)
        if region is None:
            # Too small a drag to be an intentional selection -- leave
            # whatever region (saved or none) was in effect before this,
            # rather than clearing it over an accidental click.
            if self._rect_id is not None:
                self.canvas.delete(self._rect_id)
                self._rect_id = None
            self._draw_region_rect()
            return
        self.current_region = region
        self.region_status_var.set(_format_region_status(self.current_region))
        self._draw_region_rect()

    def test_ocr(self):
        path = self._current_record_path()
        if path is None:
            messagebox.showwarning(
                "Nenhuma screenshot selecionada", "Selecione uma screenshot de referência primeiro."
            )
            return
        try:
            result = core.preview_ocr(path, region=self.current_region)
        except Exception as exc:
            messagebox.showerror("Falha ao rodar OCR", str(exc))
            return
        self.result_text.delete("1.0", "end")
        header = f"status: {result['status']} | confiança: {result['confidence']}\n\n"
        self.result_text.insert("1.0", header + (result["text"] or "(nenhum texto reconhecido)"))

    def save_region(self):
        if self.current_region is None:
            messagebox.showwarning(
                "Nenhuma região selecionada", "Arraste um retângulo sobre o tooltip na prévia antes de salvar."
            )
            return
        left, top, right, bottom = self.current_region
        try:
            core.save_ocr_region(self.conn, left_frac=left, top_frac=top, right_frac=right, bottom_frac=bottom)
        except ValueError as exc:
            messagebox.showerror("Região inválida", str(exc))
            return
        messagebox.showinfo(
            "Região salva", "Essa região será usada para recortar a imagem antes do OCR em futuras importações."
        )

    def clear_region(self):
        core.clear_ocr_region(self.conn)
        self.current_region = None
        if self._rect_id is not None:
            self.canvas.delete(self._rect_id)
            self._rect_id = None
        self.region_status_var.set(_format_region_status(self.current_region))
        messagebox.showinfo("Região removida", "A importação voltará a rodar OCR na imagem inteira.")
