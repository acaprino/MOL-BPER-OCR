import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import sys
import threading
from dotenv import load_dotenv

_SRC_DIR = Path(__file__).resolve().parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

load_dotenv()

from extraction import (
    FIELD_KEYS,
    LLM_PROVIDER,
    LLM_MODEL,
    PROVIDER_MODELS
)
from extraction.llm_factory import resolve_api_key
from gui_run import RunRequest, RunResult, run_request

# Each run saves into its own directory here (outputs/ is gitignored).
OUTPUT_ROOT = Path(__file__).resolve().parent / "outputs" / "gui"
RunUpdates = SimpleQueue[str | RunResult | Exception]

class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()

        self.title("AI Data Extractor - Multi-LLM Support")
        self.geometry("900x800")

        # Variabili
        # The key create_chat_model would resolve for the configured provider.
        self._prefilled_key = resolve_api_key(LLM_PROVIDER)
        self.api_key = tk.StringVar(value=self._prefilled_key)
        self.image_paths = []
        self.csv_path = tk.StringVar()
        self.provider_choice = tk.StringVar(value=LLM_PROVIDER)
        self.model_choice = tk.StringVar(value=LLM_MODEL)

        self.create_widgets()

    def create_widgets(self) -> None:
        # Notebook per i Tab
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.tab_config = ttk.Frame(self.notebook)
        self.tab_results = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_config, text=" ⚙️ Configurazione & Log ")
        self.notebook.add(self.tab_results, text=" 📊 Risultati ")

        # --- TAB CONFIGURAZIONE & LOG ---
        main_frame = tk.Frame(self.tab_config, padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # API Key
        tk.Label(
            main_frame,
            text="LLM API Key:",
            font=("Arial", 10, "bold"),
        ).pack(anchor=tk.W)
        tk.Entry(
            main_frame,
            textvariable=self.api_key,
            show="*",
            width=60,
        ).pack(pady=(0, 10), fill=tk.X)

        # Provider e Modello
        prov_mod_frame = tk.Frame(main_frame)
        prov_mod_frame.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            prov_mod_frame,
            text="Provider:",
            font=("Arial", 10, "bold"),
        ).grid(row=0, column=0, sticky=tk.W)
        provider_menu = tk.OptionMenu(
            prov_mod_frame,
            self.provider_choice,
            *PROVIDER_MODELS.keys(),
            command=self.update_models,
        )
        provider_menu.grid(row=1, column=0, padx=(0, 20), sticky=tk.W)

        tk.Label(
            prov_mod_frame,
            text="Modello:",
            font=("Arial", 10, "bold"),
        ).grid(row=0, column=1, sticky=tk.W)
        self.model_menu = tk.OptionMenu(
            prov_mod_frame,
            self.model_choice,
            *PROVIDER_MODELS[self.provider_choice.get()],
        )
        self.model_menu.grid(row=1, column=1, sticky=tk.W)

        # Selezione Immagini
        btn_frame = tk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=10)

        self.btn_images = tk.Button(
            btn_frame,
            text="📁 Seleziona Immagini",
            command=self.select_images,
            width=25,
        )

        self.btn_images.pack(side=tk.LEFT, padx=5)
        self.lbl_images = tk.Label(btn_frame, text="0 immagini selezionate", fg="blue")
        self.lbl_images.pack(side=tk.LEFT)

        # Selezione CSV (opzionale)
        csv_frame = tk.Frame(main_frame)
        csv_frame.pack(fill=tk.X, pady=10)

        self.btn_csv = tk.Button(
            csv_frame,
            text="📊 Seleziona CSV Ground Truth",
            command=self.select_csv,
            width=25,
        )

        self.btn_csv.pack(side=tk.LEFT, padx=5)
        self.lbl_csv_status = tk.Label(csv_frame, text="Nessun CSV", fg="gray")
        self.lbl_csv_status.pack(side=tk.LEFT)

        # Bottone Avvio
        self.btn_run = tk.Button(
            main_frame,
            text="🚀 AVVIA ESTRAZIONE DATI",
            command=self.start_extraction,
            bg="#0068c9",
            fg="white",
            font=("Arial", 12, "bold"),
            height=2,
        )

        self.btn_run.pack(pady=20, fill=tk.X)

        # Area Log
        tk.Label(main_frame, text="Log di Elaborazione:", font=("Arial", 10)).pack(anchor=tk.W)
        self.log_area = scrolledtext.ScrolledText(main_frame, height=12, font=("Consolas", 9))
        self.log_area.pack(fill=tk.BOTH, expand=True)

        # --- TAB RISULTATI ---
        self.setup_results_tab()

    def update_models(self, provider: str) -> None:
        # A prefilled key follows the provider; a key the operator typed stays.
        if self.api_key.get() == self._prefilled_key:
            self._prefilled_key = resolve_api_key(provider)
            self.api_key.set(self._prefilled_key)
        models = PROVIDER_MODELS.get(provider, [])
        self.model_choice.set(models[0] if models else "")
        menu = self.model_menu["menu"]
        menu.delete(0, "end")
        for m in models:
            menu.add_command(label=m, command=lambda value=m: self.model_choice.set(value))

    def setup_results_tab(self):
        paned = ttk.PanedWindow(self.tab_results, orient=tk.VERTICAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        summary_frame = ttk.LabelFrame(paned, text=" Riepilogo ")
        self.summary_text = scrolledtext.ScrolledText(
            summary_frame,
            height=12,
            font=("Consolas", 10),
            bg="#f8f9fa",
        )

        self.summary_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        paned.add(summary_frame, weight=1)

        details_frame = ttk.LabelFrame(paned, text=" Dati Estratti ")
        paned.add(details_frame, weight=2)

        tree_frame = ttk.Frame(details_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.tree = ttk.Treeview(tree_frame, columns=("value", "conf"), show="tree headings")
        self.tree.heading("#0", text="Immagine / Campo")
        self.tree.heading("value", text="Valore Estratto")
        self.tree.heading("conf", text="Confidenza")

        self.tree.column("#0", width=250)
        self.tree.column("value", width=400)
        self.tree.column("conf", width=100, anchor=tk.CENTER)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def select_images(self):
        files = filedialog.askopenfilenames(
            title="Seleziona immagini",
            filetypes=[("Immagini", "*.png *.jpg *.jpeg")],
        )

        if files:
            self.image_paths = list(files)
            self.lbl_images.config(text=f"{len(self.image_paths)} immagini selezionate", fg="green")

    def select_csv(self):
        file = filedialog.askopenfilename(title="Seleziona CSV", filetypes=[("CSV", "*.csv")])
        if file:
            self.csv_path.set(file)
            self.lbl_csv_status.config(text=os.path.basename(file), fg="green")

    def log(self, message):
        self.log_area.insert(tk.END, message + "\n")
        self.log_area.see(tk.END)

    def show_log_guide(self):
        self.log("GUIDA LOG:")
        self.log("1. Seleziona una o più immagini da elaborare.")
        self.log("2. Se disponibile, seleziona anche il CSV di Ground Truth.")
        self.log("3. Premi Avvia Estrazione per iniziare il processo.")
        self.log("4. 'Completato: <screen>' indica una schermata processata correttamente.")
        self.log("5. 'Errore su <screen>: ...' indica un problema su una schermata specifica.")
        self.log("6. A fine processo vengono salvati JSON, CSV e report di confronto se il CSV è presente,")
        self.log(f"   in una nuova cartella per ogni elaborazione sotto {OUTPUT_ROOT}.")
        self.log("-" * 60)

    def start_extraction(self) -> None:
        if not self.api_key.get():
            messagebox.showerror("Errore", "Inserisci la API Key!")
            return
        if not self.image_paths:
            messagebox.showerror("Errore", "Seleziona almeno un'immagine!")
            return

        # Read the selection here, on the Tk thread: the worker sees only this
        # snapshot, never the widgets.
        request = RunRequest(
            image_paths=tuple(self.image_paths),
            csv_path=self.csv_path.get(),
            provider=self.provider_choice.get(),
            model=self.model_choice.get(),
            api_key=self.api_key.get(),
        )
        self._set_running(True)
        self.log_area.delete(1.0, tk.END)
        self.show_log_guide()

        updates = RunUpdates()
        thread = threading.Thread(target=self.run_process, args=(request, updates))
        thread.start()
        self.after(20, self._drain_updates, updates)

    def _set_running(self, running: bool) -> None:
        state = tk.DISABLED if running else tk.NORMAL
        for button in (self.btn_run, self.btn_images, self.btn_csv):
            button.config(state=state)

    @staticmethod
    def run_process(request: RunRequest, updates: RunUpdates) -> None:
        """Never call Tk from the worker, even to schedule a timer."""
        try:
            result = run_request(request, OUTPUT_ROOT, updates.put)
        except Exception as e:
            updates.put(e)
        else:
            updates.put(result)

    def _drain_updates(self, updates: RunUpdates) -> None:
        """Deliver progress in order and stop polling after the one terminal event."""
        for _ in range(100):
            try:
                event = updates.get_nowait()
            except Empty:
                break
            if isinstance(event, Exception):
                self.log(f"ERRORE GENERALE: {event}")
                self._fail_run(str(event))
                return
            if isinstance(event, RunResult):
                self.log("PROCESSO COMPLETATO!")
                self._finish_run(event)
                return
            self.log(event)
        self.after(20, self._drain_updates, updates)

    def _finish_run(self, result: RunResult) -> None:
        self._set_running(False)
        self.display_results(result.outputs, result.metrics)
        messagebox.showinfo("Successo", "Estrazione completata!")

    def _fail_run(self, message: str) -> None:
        self._set_running(False)
        messagebox.showerror("Errore", f"Si è verificato un errore: {message}")

    def display_results(self, outputs, metrics=None):
        self.summary_text.delete(1.0, tk.END)
        for item in self.tree.get_children():
            self.tree.delete(item)

        lines = []
        if metrics:
            lines.append("=== VALUTAZIONE ACCURATEZZA ===")
            lines.append(f"OVERALL (RAW):      {metrics.get('acc_raw', 0):.2%}")
            lines.append(f"OVERALL (FILTERED): {metrics.get('acc_filt', 0):.2%}")
            lines.append("")
            lines.append("Per-field Accuracy (FILTERED):")
            per_field = metrics.get('per_field_filt', {})
            for k, (c, t) in sorted(per_field.items()):
                lines.append(f"  {k:30s} {c:3d}/{t:3d} = {(c/t):.2%}")
            lines.append("\n" + "="*50 + "\n")

        lines.append("=== RIEPILOGO COSTI E STATUS ===")
        total_cost = 0.0
        total_tokens = 0
        total_calls = 0
        for scr, out in outputs.items():
            agg = out.get("_meta_agg", {})
            cost = float(agg.get("estimated_cost_usd", 0.0) or 0.0)
            toks = int(agg.get("total_tokens", 0) or 0)
            calls = int(agg.get("calls", 0) or 0)
            total_cost += cost
            total_tokens += toks
            total_calls += calls
            lines.append(
                f"  {scr:15s} | Chiamate: {calls:2d} | "
                f"Tokens: {toks:5d} | Costo: ${cost:.4f} | "
                f"Status: {out.get('_status')}"
            )

        lines.append("-" * 70)
        lines.append(
            f" TOTALE | Chiamate: {total_calls} | "
            f"Tokens: {total_tokens} | Costo: ${total_cost:.4f}"
        )

        self.summary_text.insert(tk.END, "\n".join(lines))

        for scr, out in outputs.items():
            parent = self.tree.insert("", tk.END, text=scr, open=True)

            canonical_fields = out.get("canonical_fields") or []
            if canonical_fields:
                for entry in canonical_fields:
                    val = entry.get("value")
                    conf = entry.get("confidence", 0.0)
                    if val is None or str(val).strip() == "":
                        continue

                    display_name = entry.get("display_name") or entry.get("schema_key")
                    page_name = entry.get("page_name")
                    node_text = (
                        f"[{page_name}] {display_name}"
                        if page_name
                        else str(display_name)
                    )

                    self.tree.insert(
                        parent,
                        tk.END,
                        text=node_text,
                        values=(val, f"{conf:.2f}"),
                    )
            else:
                fields = out.get("fields", {})
                for f_key in FIELD_KEYS:
                    f_data = fields.get(f_key)
                    if f_data and isinstance(f_data, dict):
                        val = f_data.get("value")
                        conf = f_data.get("confidence", 0.0)
                        if val is not None and str(val).strip() != "":
                            self.tree.insert(
                                parent,
                                tk.END,
                                text=f_key,
                                values=(val, f"{conf:.2f}"),
                            )
            for tbl_name in ["soggetti", "fidi", "garanzie"]:
                tbl_data = out.get(tbl_name, [])
                if tbl_data:
                    tbl_parent = self.tree.insert(
                        parent,
                        tk.END,
                        text=tbl_name.upper(),
                        values=("", ""),
                    )
                    for i, row in enumerate(tbl_data):
                        row_parent = self.tree.insert(
                            tbl_parent,
                            tk.END,
                            text=f"Elemento {i+1}",
                            values=("", ""),
                        )
                        for k, v in row.items():
                            if (
                                v is not None
                                and str(v).strip() != ""
                                and k not in ("confidence", "evidence_text")
                            ):
                                self.tree.insert(
                                    row_parent,
                                    tk.END,
                                    text=k,
                                    values=(v, ""),
                                )


        self.notebook.select(self.tab_results)

if __name__ == "__main__":
    app = App()
    app.mainloop()
