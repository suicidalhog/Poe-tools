"""Tkinter window showing crafting-affix suggestions for one item base.

This is the user-facing half of ``craft_lookup.py``. The first lookup
for a league-fresh database downloads RePoE's reference datasets
(mods.min.json is ~15 MB, base_items.min.json ~2 MB, plus the smaller
essences/fossils/crafting_bench_options datasets) -- that runs in a
background thread with a status label, the same pattern ``app.py``
already uses for importing, so the GUI doesn't freeze while it downloads.

Four tabs, one per ``craft_lookup`` capability:

- "Afixos abertos": the original open prefix/suffix pool
  (``suggest_crafts``) -- possible, not guaranteed.
- "Essências": every essence with a guaranteed mod for this base
  (``suggest_essence_options``) -- a deterministic fact, not a maybe.
- "Bancada de crafting": Crafting Bench options that add a fixed mod
  (``suggest_bench_crafts``) -- also deterministic, for the currency
  cost shown.
- "Fósseis": pick one fossil by name to see its forced mods, whether
  it's even usable on this base, and a qualitative boosted/suppressed/
  unaffected tag on the open-affix pool (``suggest_fossil_effects``) --
  this one is NOT a recomputed probability; see that function's
  docstring for why.

The first three tabs share one "Consultar" pass (one background worker,
one round of network/cache traffic); the fossil tab needs a second,
per-fossil query once the user picks which fossil to inspect, so it
gets its own small worker + queue.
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

_FOSSIL_STATUS_LABELS = {
    "sem_base": "Nenhum nome de base extraído para este registro.",
    "sem_fossil": "Escolha um fóssil na lista.",
    "base_nao_encontrada": "Nenhuma base do RePoE com esse nome exato foi encontrada.",
    "fossil_nao_encontrado": "Nenhum fóssil do RePoE com esse nome exato foi encontrado.",
}


class CraftSuggestionWindow(tk.Toplevel):
    def __init__(self, master, db_path, base_name: str | None, item_level: int | None = None):
        super().__init__(master)
        self.db_path = db_path
        self.base_name = base_name
        self.item_level = item_level
        self.title(f"Sugestão de craft — {base_name or '(sem nome)'}")
        self.geometry("820x600")
        self._progress_queue: "queue.Queue[tuple]" = queue.Queue()
        self._fossil_queue: "queue.Queue[tuple]" = queue.Queue()
        self._fossil_names: list[str] = []
        self._build()
        self._run_lookup(force_refresh=False)

    def _build(self):
        banner = (
            "Sugestão apenas: afixos abertos (aba \"Afixos abertos\") mostram o que é "
            "TECNICAMENTE POSSÍVEL nesta base hoje, segundo dados públicos do RePoE "
            "(github.com/brather1ng/RePoE) — nunca uma garantia, nem uma probabilidade real "
            "(não modela peso relativo entre mods concorrentes). Já essências e bancada de "
            "crafting SÃO garantidas (para o custo mostrado) -- ver as abas correspondentes. "
            "Fósseis mostram efeitos garantidos (mods forçados, se podem ser usados nesta base) "
            "mais uma indicação qualitativa (reforçado/suprimido) -- nunca um peso recalculado."
        )
        ttk.Label(self, text=banner, wraplength=780, justify="left", padding=8).pack(fill="x")

        controls = ttk.Frame(self, padding=(8, 0))
        controls.pack(fill="x")
        self.refresh_btn = ttk.Button(
            controls, text="Forçar nova busca dos dados do RePoE", command=lambda: self._run_lookup(force_refresh=True)
        )
        self.refresh_btn.pack(side="left")

        self.status = tk.StringVar(value="Consultando...")
        ttk.Label(self, textvariable=self.status, padding=8).pack(fill="x")

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=4)

        affix_tab = ttk.Frame(notebook)
        notebook.add(affix_tab, text="Afixos abertos")
        prefix_frame = ttk.Frame(affix_tab)
        prefix_frame.pack(side="left", fill="both", expand=True, padx=(0, 4), pady=4)
        ttk.Label(prefix_frame, text="Prefixos possíveis").pack(anchor="w")
        self.prefix_list = tk.Listbox(prefix_frame)
        self.prefix_list.pack(fill="both", expand=True)
        suffix_frame = ttk.Frame(affix_tab)
        suffix_frame.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        ttk.Label(suffix_frame, text="Sufixos possíveis").pack(anchor="w")
        self.suffix_list = tk.Listbox(suffix_frame)
        self.suffix_list.pack(fill="both", expand=True)

        essence_tab = ttk.Frame(notebook)
        notebook.add(essence_tab, text="Essências")
        ttk.Label(
            essence_tab, text="Mod garantido ao usar cada essência nesta base (não filtrado por Item Level -- ver aviso acima).",
            wraplength=760, justify="left", padding=(4, 4),
        ).pack(anchor="w")
        self.essence_list = tk.Listbox(essence_tab)
        self.essence_list.pack(fill="both", expand=True, padx=4, pady=(0, 4))

        bench_tab = ttk.Frame(notebook)
        notebook.add(bench_tab, text="Bancada de crafting")
        ttk.Label(
            bench_tab, text="Mods garantidos disponíveis na bancada de crafting para esta base (mestre, custo, mod).",
            wraplength=760, justify="left", padding=(4, 4),
        ).pack(anchor="w")
        self.bench_list = tk.Listbox(bench_tab)
        self.bench_list.pack(fill="both", expand=True, padx=4, pady=(0, 4))

        fossil_tab = ttk.Frame(notebook)
        notebook.add(fossil_tab, text="Fósseis")
        fossil_controls = ttk.Frame(fossil_tab, padding=(4, 4))
        fossil_controls.pack(fill="x")
        ttk.Label(fossil_controls, text="Fóssil:").pack(side="left")
        self.fossil_var = tk.StringVar(value="")
        self.fossil_combo = ttk.Combobox(fossil_controls, textvariable=self.fossil_var, state="readonly", width=40)
        self.fossil_combo.pack(side="left", padx=(4, 4))
        self.fossil_query_btn = ttk.Button(fossil_controls, text="Consultar fóssil", command=self._run_fossil_lookup)
        self.fossil_query_btn.pack(side="left")

        self.fossil_status = tk.StringVar(value="Escolha um fóssil e clique em \"Consultar fóssil\".")
        ttk.Label(fossil_tab, textvariable=self.fossil_status, wraplength=760, justify="left", padding=(4, 0)).pack(
            anchor="w"
        )

        self.fossil_forced_list = tk.Listbox(fossil_tab, height=4)
        ttk.Label(fossil_tab, text="Mods sempre adicionados por este fóssil:", padding=(4, 4)).pack(anchor="w")
        self.fossil_forced_list.pack(fill="x", padx=4)

        fossil_lists_frame = ttk.Frame(fossil_tab)
        fossil_lists_frame.pack(fill="both", expand=True, padx=4, pady=4)
        fossil_prefix_frame = ttk.Frame(fossil_lists_frame)
        fossil_prefix_frame.pack(side="left", fill="both", expand=True, padx=(0, 4))
        ttk.Label(fossil_prefix_frame, text="Prefixos (reforçado/suprimido/inalterado)").pack(anchor="w")
        self.fossil_prefix_list = tk.Listbox(fossil_prefix_frame)
        self.fossil_prefix_list.pack(fill="both", expand=True)
        fossil_suffix_frame = ttk.Frame(fossil_lists_frame)
        fossil_suffix_frame.pack(side="left", fill="both", expand=True, padx=(4, 0))
        ttk.Label(fossil_suffix_frame, text="Sufixos (reforçado/suprimido/inalterado)").pack(anchor="w")
        self.fossil_suffix_list = tk.Listbox(fossil_suffix_frame)
        self.fossil_suffix_list.pack(fill="both", expand=True)

    # -- Main lookup: open affixes + essences + bench crafts + fossil name list --

    def _run_lookup(self, *, force_refresh: bool):
        self.refresh_btn.configure(state="disabled")
        self.status.set(
            "Consultando RePoE... a primeira busca baixa ~17 MB de dados de referência "
            "e pode levar um tempo, dependendo da conexão."
        )
        for widget in (self.prefix_list, self.suffix_list, self.essence_list, self.bench_list):
            widget.delete(0, "end")
        base_name = self.base_name
        item_level = self.item_level
        db_path = self.db_path

        def worker():
            try:
                worker_conn = connect_database(db_path)
                try:
                    crafts = cl.suggest_crafts(
                        worker_conn, base_name=base_name, item_level=item_level, force_refresh=force_refresh,
                    )
                    essences = cl.suggest_essence_options(worker_conn, base_name=base_name, force_refresh=force_refresh)
                    bench = cl.suggest_bench_crafts(worker_conn, base_name=base_name, force_refresh=force_refresh)
                    fossils = cl.get_dataset(worker_conn, "fossils", force_refresh=force_refresh)
                    fossil_names = sorted({
                        (f.get("name") or "").strip() for f in fossils.values() if (f.get("name") or "").strip()
                    })
                finally:
                    worker_conn.close()
                self._progress_queue.put(("done", {
                    "crafts": crafts, "essences": essences, "bench": bench, "fossil_names": fossil_names,
                }))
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
        self._show_result(payload["crafts"])
        self._show_essence_options(payload["essences"])
        self._show_bench_crafts(payload["bench"])
        self._fossil_names = payload["fossil_names"]
        self.fossil_combo["values"] = self._fossil_names
        if self._fossil_names and not self.fossil_var.get():
            self.fossil_var.set(self._fossil_names[0])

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

    def _show_essence_options(self, result: dict):
        if result["status"] != "ok":
            self.essence_list.insert("end", _STATUS_LABELS.get(result["status"], result["status"]))
            return
        if not result["options"]:
            self.essence_list.insert("end", "Nenhuma essência tem mod garantido para esta base.")
            return
        for option in result["options"]:
            self.essence_list.insert("end", _format_essence_option(option))

    def _show_bench_crafts(self, result: dict):
        if result["status"] != "ok":
            self.bench_list.insert("end", _STATUS_LABELS.get(result["status"], result["status"]))
            return
        if not result["options"]:
            self.bench_list.insert("end", "Nenhuma opção de bancada de crafting encontrada para esta base.")
            return
        for option in result["options"]:
            self.bench_list.insert("end", _format_bench_option(option))

    # -- Fossil tab: a second, per-fossil lookup --

    def _run_fossil_lookup(self):
        fossil_name = self.fossil_var.get().strip() or None
        self.fossil_query_btn.configure(state="disabled")
        self.fossil_status.set("Consultando...")
        self.fossil_forced_list.delete(0, "end")
        self.fossil_prefix_list.delete(0, "end")
        self.fossil_suffix_list.delete(0, "end")
        base_name = self.base_name
        item_level = self.item_level
        db_path = self.db_path

        def worker():
            try:
                worker_conn = connect_database(db_path)
                try:
                    result = cl.suggest_fossil_effects(
                        worker_conn, base_name=base_name, fossil_name=fossil_name, item_level=item_level,
                    )
                finally:
                    worker_conn.close()
                self._fossil_queue.put(("done", result))
            except Exception as exc:
                self._fossil_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()
        self.after(80, self._poll_fossil)

    def _poll_fossil(self):
        try:
            kind, payload = self._fossil_queue.get_nowait()
        except queue.Empty:
            self.after(80, self._poll_fossil)
            return
        self.fossil_query_btn.configure(state="normal")
        if kind == "error":
            self.fossil_status.set("Falha ao consultar o fóssil.")
            messagebox.showerror("Falha na consulta de fóssil", payload)
            return
        self._show_fossil_result(payload)

    def _show_fossil_result(self, result: dict):
        status = result["status"]
        if status != "ok":
            self.fossil_status.set(_FOSSIL_STATUS_LABELS.get(status, status))
            return
        usability = "PODE ser usado nesta base." if result["usable_on_this_base"] else (
            "NÃO pode ser usado nesta base (allowed_tags/forbidden_tags do fóssil não batem com esta base)."
        )
        boosted = ", ".join(result["boosted_tags"]) or "nenhuma"
        suppressed = ", ".join(result["suppressed_tags"]) or "nenhuma"
        self.fossil_status.set(
            f"{usability} Tags reforçadas: {boosted}. Tags suprimidas: {suppressed}. "
            "(Reforçado/suprimido é só uma indicação qualitativa -- nunca um peso recalculado.)"
        )
        if not result["forced_mods"]:
            self.fossil_forced_list.insert("end", "(nenhum mod é sempre adicionado por este fóssil)")
        for mod in result["forced_mods"]:
            self.fossil_forced_list.insert("end", _format_mod(mod))
        for mod in result["prefixes"]:
            self.fossil_prefix_list.insert("end", f"[{_FOSSIL_EFFECT_LABELS[mod['fossil_effect']]}] {_format_mod(mod)}")
        for mod in result["suffixes"]:
            self.fossil_suffix_list.insert("end", f"[{_FOSSIL_EFFECT_LABELS[mod['fossil_effect']]}] {_format_mod(mod)}")


_FOSSIL_EFFECT_LABELS = {
    "boosted": "reforçado",
    "suppressed": "suprimido",
    "unaffected": "inalterado",
}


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


def _format_essence_option(option: dict) -> str:
    corruption_note = " (só via corrupção)" if option.get("is_corruption_only") else ""
    return f"[Tier {option['tier']}] {option['essence_name']}{corruption_note} -> {_format_mod(option['forced_mod'])}"


def _format_bench_option(option: dict) -> str:
    cost = ", ".join(f"{c['amount']}x {c['name']}" for c in option["cost"]) or "custo não resolvido"
    return f"[{option['master']}, tier {option['bench_tier']}, custo: {cost}] {_format_mod(option['mod'])}"
