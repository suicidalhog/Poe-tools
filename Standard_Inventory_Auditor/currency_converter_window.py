"""Tkinter window: a currency/fragment conversion reference via poe.ninja.

Deliberately NOT a flip/arbitrage finder -- see
``price_lookup.convert_currency``'s docstring for why: poe.ninja's
``pay``/``receive`` fields (which a real arbitrage calculation would
need) are not well enough documented, and were found to disagree with
``chaosEquivalent`` for at least one currency when checked against a
live response. This only ever compares ``chaosEquivalent`` values.
"""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import price_lookup as pl
from core import connect_database

_STATUS_LABELS = {
    "sem_dado": "Informe os dois nomes de moeda.",
    "nao_encontrado": "Uma ou ambas as moedas não foram encontradas para esta liga.",
}


class CurrencyConverterWindow(tk.Toplevel):
    def __init__(self, master, db_path):
        super().__init__(master)
        self.db_path = db_path
        self.title("Conversor de moeda (referência, poe.ninja)")
        self.geometry("480x260")
        self._progress_queue: "queue.Queue[tuple]" = queue.Queue()
        self._build()

    def _build(self):
        banner = (
            "Conversão de referência pelo preço médio (chaosEquivalent) do poe.ninja. "
            "NÃO é um indicador de lucro de flip: não considera o spread entre compra e "
            "venda nem a liquidez de cada anúncio. Trate como ponto de partida, não como "
            "oportunidade garantida."
        )
        ttk.Label(self, text=banner, wraplength=440, justify="left", padding=8).pack(fill="x")

        form = ttk.Frame(self, padding=8)
        form.pack(fill="x")

        ttk.Label(form, text="Quantidade:").grid(row=0, column=0, sticky="w", pady=2)
        self.amount_var = tk.StringVar(value="1")
        ttk.Entry(form, textvariable=self.amount_var, width=12).grid(row=0, column=1, sticky="w")

        ttk.Label(form, text="De (ex.: Divine Orb):").grid(row=1, column=0, sticky="w", pady=2)
        self.from_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.from_var, width=24).grid(row=1, column=1, sticky="w")

        ttk.Label(form, text="Para (ex.: Exalted Orb):").grid(row=2, column=0, sticky="w", pady=2)
        self.to_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.to_var, width=24).grid(row=2, column=1, sticky="w")

        ttk.Label(form, text="Liga:").grid(row=3, column=0, sticky="w", pady=2)
        self.league_var = tk.StringVar(value=pl.DEFAULT_LEAGUE)
        ttk.Entry(form, textvariable=self.league_var, width=12).grid(row=3, column=1, sticky="w")

        self.convert_btn = ttk.Button(self, text="Converter", command=self._run_conversion)
        self.convert_btn.pack(pady=4)

        self.result_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.result_var, padding=8, wraplength=440, justify="left").pack(fill="x")

    def _run_conversion(self):
        try:
            amount = float(self.amount_var.get().replace(",", "."))
        except ValueError:
            messagebox.showwarning("Quantidade inválida", "Informe um número válido para a quantidade.")
            return
        from_name = self.from_var.get().strip()
        to_name = self.to_var.get().strip()
        league = self.league_var.get().strip() or pl.DEFAULT_LEAGUE
        self.convert_btn.configure(state="disabled")
        self.result_var.set("Consultando poe.ninja...")

        db_path = self.db_path

        def worker():
            try:
                worker_conn = connect_database(db_path)
                try:
                    result = pl.convert_currency(
                        worker_conn, from_name=from_name, to_name=to_name, amount=amount, league=league,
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
        self.convert_btn.configure(state="normal")
        if kind == "error":
            self.result_var.set("Falha na consulta.")
            messagebox.showerror("Falha na conversão", payload)
            return
        self._show_result(payload)

    def _show_result(self, result: dict):
        status = result["status"]
        if status != "ok":
            self.result_var.set(_STATUS_LABELS.get(status, status))
            return
        self.result_var.set(
            f"{result['amount_in']:g} {result['from']['matched_name']} "
            f"≈ {result['amount_out']:,.4g} {result['to']['matched_name']}\n"
            f"(liga {result['league']}; {result['from']['matched_name']} = "
            f"{result['from']['chaos_value']:,.4g} chaos, "
            f"{result['to']['matched_name']} = {result['to']['chaos_value']:,.4g} chaos)"
        )
