from __future__ import annotations

import random
import tkinter as tk
from tkinter import ttk

from oraculo_numerico import OraculoNumerico
from word_grammar import LexiconStore, WordGrammarEngine
from collections import defaultdict



BG = "#0b1210"
CARD = "#121c19"
CARD_2 = "#0f1714"
BORDER = "#25322c"
TEXT = "#eef3ef"
MUTED = "#8f9b94"
ACCENT = "#d38a2d"
ACCENT_2 = "#4f8f73"
BUTTON = "#1d2a25"
BUTTON_ACTIVE = "#2a4038"
SUCCESS_BG = "#183326"
SUCCESS_FG = "#d8f5e5"
ERROR_BG = "#3a1d19"
ERROR_FG = "#ffd8d1"


class OraculoNumericoApp:
    def __init__(
        self,
        root: tk.Tk,
        initial_input: str = "",
        initial_phrase: str = "",
        initial_phrase_mode: str = "organizar",
        lexicons_dir: str | None = None,
    ) -> None:
        self.root = root
        self.rng = random.SystemRandom()
        self.lexicon_store = LexiconStore(lexicons_dir)
        self.machine = OraculoNumerico(self.lexicon_store)
        self.word_engine = WordGrammarEngine(self.lexicon_store)
        self.numeric_layout_mode = ""
        self.animation_job: str | None = None
        self.current_trace = []
        self.graph_step_index = 0
        self.last_numeric_result = None

        self.input_var = tk.StringVar(value=initial_input)
        self.status_var = tk.StringVar(value="Listo para evaluar")
        self.state_var = tk.StringVar(value="Estado final: -")
        self.output_var = tk.StringVar(value="Salida: -")
        self.error_var = tk.StringVar(value="Error: -")
        self.vocabulary_var = tk.StringVar(value=self.machine.vocabulary.summary())
        self.lexicon_status_var = tk.StringVar(value=self._lexicon_status_message())
        self.graph_status_var = tk.StringVar(
            value="El grafo espera una secuencia. Recorre q0, q1, q2, q3 y q4 antes de qA."
        )
        self.phrase_var = tk.StringVar(value=initial_phrase)
        self.phrase_mode_var = tk.StringVar(value=initial_phrase_mode)
        self.phrase_status_var = tk.StringVar(value=self.word_engine.summary())
        self.phrase_output_var = tk.StringVar(value="Frase final: -")
        self.phrase_error_var = tk.StringVar(value="Error: -")
        self.phrase_verdict_var = tk.StringVar(
            value="Veredicto: pendiente de verificacion"
        )

        self._setup_window()
        self._build_styles()
        self._build_layout()
        self._bind_events()
        self._update_vocabulary_view()
        self._refresh_phrase_status()
        self._set_phrase_verdict("Veredicto: pendiente de verificacion", None)
        self.root.after_idle(lambda: self._apply_numeric_layout(force=True))

        if initial_input:
            self.run()
        if initial_phrase:
            self.notebook.select(self.phrase_tab)
            self.analyze_phrase()

    def _setup_window(self) -> None:
        self.root.title("Oraculo Numerico - Validador gramatical")
        self.root.configure(bg=BG)
        self.root.minsize(1120, 760)

        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        target_width = min(1580, screen_width - 80)
        target_height = min(940, screen_height - 80)

        try:
            self.root.state("zoomed")
        except tk.TclError:
            self.root.geometry(f"{target_width}x{target_height}")

    def _build_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "App.Treeview",
            background=CARD_2,
            fieldbackground=CARD_2,
            foreground=TEXT,
            rowheight=30,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
        )
        style.configure(
            "App.Treeview.Heading",
            background=CARD,
            foreground=TEXT,
            relief="flat",
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "App.Treeview",
            background=[("selected", "#28483d")],
            foreground=[("selected", TEXT)],
        )
        style.configure(
            "App.TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0)
        )
        style.configure(
            "App.TNotebook.Tab",
            background=BUTTON,
            foreground=TEXT,
            padding=(18, 10),
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
        )
        style.map(
            "App.TNotebook.Tab",
            background=[("selected", CARD)],
            foreground=[("selected", TEXT)],
        )

    def _build_layout(self) -> None:
        self.root.grid_rowconfigure(0, weight=0)
        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        header = tk.Frame(self.root, bg=BG)
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))
        header.grid_columnconfigure(0, weight=1)

        title = tk.Label(
            header,
            text="Oraculo Numerico  🐾",
            bg=BG,
            fg=TEXT,
            font=("Segoe UI", 18, "bold"),
        )
        title.grid(row=0, column=0, sticky="w")

        self.subtitle_label = tk.Label(
            header,
            text=(
                "Maquina numerica de 5 estados con grafo animado y verificador gramatical. "
                "Separo ambas tareas para que todo quepa sin maltratar la pantalla."
            ),
            bg=BG,
            fg=MUTED,
            justify="left",
            font=("Segoe UI", 9),
            wraplength=980,
        )
        self.subtitle_label.grid(row=1, column=0, sticky="w", pady=(2, 0))

        self.notebook = ttk.Notebook(self.root, style="App.TNotebook")
        self.notebook.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))

        self.numeric_tab = tk.Frame(self.notebook, bg=BG)
        self.phrase_tab = tk.Frame(self.notebook, bg=BG)
        self.notebook.add(self.numeric_tab, text="Maquina numerica")
        self.notebook.add(self.phrase_tab, text="Verificador gramatical")

        self.numeric_tab.grid_rowconfigure(0, weight=1)
        self.numeric_tab.grid_columnconfigure(0, weight=1)
        self.phrase_tab.grid_rowconfigure(0, weight=1)
        self.phrase_tab.grid_columnconfigure(0, weight=1)

        self.numeric_content = tk.Frame(self.numeric_tab, bg=BG)
        self.numeric_content.grid(row=0, column=0, sticky="nsew")

        self.input_card = self._build_input_card(self.numeric_content)
        self.graph_card = self._build_graph_card(self.numeric_content)
        self.result_card = self._build_result_card(self.numeric_content)
        self.trace_card = self._build_trace_card(self.numeric_content)
        self.phrase_card = self._build_phrase_card(self.phrase_tab)
        self.phrase_card.grid(row=0, column=0, sticky="nsew")

    def _card(self, parent: tk.Widget, title: str) -> tuple[tk.Frame, tk.Frame]:
        outer = tk.Frame(
            parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1
        )
        outer.grid_columnconfigure(0, weight=1)

        accent = tk.Frame(outer, bg=ACCENT, height=3)
        accent.grid(row=0, column=0, sticky="ew")

        header = tk.Frame(outer, bg=CARD)
        header.grid(row=1, column=0, sticky="ew", padx=12, pady=(10, 0))
        header.grid_columnconfigure(0, weight=1)

        label = tk.Label(
            header,
            text=title,
            bg=CARD,
            fg=TEXT,
            font=("Segoe UI", 12, "bold"),
        )
        label.grid(row=0, column=0, sticky="w")

        body = tk.Frame(outer, bg=CARD)
        body.grid(row=2, column=0, sticky="nsew", padx=12, pady=10)
        outer.grid_rowconfigure(2, weight=1)
        return outer, body

    def _build_input_card(self, parent: tk.Widget) -> tk.Frame:
        card, body = self._card(parent, "🐾 Entrada numerica")
        body.grid_columnconfigure(0, weight=1)

        self.input_hint_label = tk.Label(
            body,
            text="Ingresa una secuencia de 5 digitos, uno por cada estado q0-q4. Ejemplo: 14459",
            bg=CARD,
            fg=MUTED,
            justify="left",
            font=("Segoe UI", 9),
            wraplength=480,
        )
        self.input_hint_label.grid(row=0, column=0, sticky="w", pady=(0, 6))

        self.entry = tk.Entry(
            body,
            textvariable=self.input_var,
            bg=CARD_2,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=("Consolas", 14),
        )
        self.entry.grid(row=1, column=0, sticky="ew", ipady=6, pady=(0, 8))

        primary_row = tk.Frame(body, bg=CARD)
        primary_row.grid(row=2, column=0, sticky="ew", pady=(0, 6))
        secondary_row = tk.Frame(body, bg=CARD)
        secondary_row.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        for container in (primary_row, secondary_row):
            for col in range(3):
                container.grid_columnconfigure(col, weight=1)

        self._make_button(primary_row, "Evaluar", self.run, ACCENT, BG).grid(
            row=0, column=0, sticky="ew", padx=(0, 4)
        )
        self._make_button(
            primary_row, "Aleatorio", self.generate_random_example, BUTTON, TEXT
        ).grid(row=0, column=1, sticky="ew", padx=4)
        self._make_button(
            primary_row, "Ejemplo", self.load_valid_example, BUTTON, TEXT
        ).grid(row=0, column=2, sticky="ew", padx=(4, 0))

        self._make_button(
            secondary_row, "Mezclar", self.randomize_words, BUTTON, TEXT
        ).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self._make_button(
            secondary_row, "Recargar TXT", self.reload_lexicons, BUTTON, TEXT
        ).grid(row=0, column=1, sticky="ew", padx=4)
        self._make_button(
            secondary_row, "Limpiar", self.clear_numeric, BUTTON, TEXT
        ).grid(row=0, column=2, sticky="ew", padx=(4, 0))

        mapping_caption = tk.Label(
            body,
            text="Vocabulario activo por estado",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
        )
        mapping_caption.grid(row=4, column=0, sticky="w", pady=(2, 2))

        self.mapping_label = tk.Label(
            body,
            textvariable=self.vocabulary_var,
            bg=CARD_2,
            fg=TEXT,
            anchor="w",
            justify="left",
            wraplength=480,
            font=("Consolas", 9),
            padx=12,
            pady=8,
        )
        self.mapping_label.grid(row=5, column=0, sticky="ew", pady=(0, 6))

        self.lexicon_status_label = tk.Label(
            body,
            textvariable=self.lexicon_status_var,
            bg=CARD,
            fg=ACCENT_2,
            justify="left",
            font=("Segoe UI", 8),
            wraplength=480,
        )
        self.lexicon_status_label.grid(row=6, column=0, sticky="w", pady=(2, 0))
        return card

    def _build_graph_card(self, parent: tk.Widget) -> tk.Frame:
        card, body = self._card(parent, "🐾 Grafo con movimiento")
        body.grid_columnconfigure(0, weight=1)

        self.graph_description_label = tk.Label(
            body,
            text=(
                "Cada flecha consume un digito y mueve la maquina. "
                "Puedes reproducir el recorrido completo o avanzar paso por paso."
            ),
            bg=CARD,
            fg=MUTED,
            justify="left",
            font=("Segoe UI", 9),
            wraplength=480,
        )
        self.graph_description_label.grid(row=0, column=0, sticky="w", pady=(0, 6))

        self.graph_canvas = tk.Canvas(
            body,
            bg=CARD_2,
            height=240,
            highlightthickness=1,
            highlightbackground=BORDER,
            relief="flat",
        )
        self.graph_canvas.grid(row=1, column=0, sticky="ew")

        controls = tk.Frame(body, bg=CARD)
        controls.grid(row=2, column=0, sticky="ew", pady=(8, 6))
        for col in range(4):
            controls.grid_columnconfigure(col, weight=1)

        self._make_button(controls, "Reproducir", self.play_graph, ACCENT, BG).grid(
            row=0, column=0, sticky="ew", padx=(0, 4)
        )
        self._make_button(controls, "Paso", self.advance_graph_step, BUTTON, TEXT).grid(
            row=0, column=1, sticky="ew", padx=4
        )
        self._make_button(controls, "Reiniciar", self.reset_graph, BUTTON, TEXT).grid(
            row=0, column=2, sticky="ew", padx=4
        )
        self._make_button(
            controls, "Copiar DOT", self.copy_graph_dot, BUTTON, TEXT
        ).grid(row=0, column=3, sticky="ew", padx=(4, 0))

        self.graph_status_label = tk.Label(
            body,
            textvariable=self.graph_status_var,
            bg=CARD,
            fg=ACCENT_2,
            justify="left",
            anchor="w",
            font=("Segoe UI", 8),
            wraplength=480,
        )
        self.graph_status_label.grid(row=3, column=0, sticky="ew")
        return card

    def _build_result_card(self, parent: tk.Widget) -> tk.Frame:
        card, body = self._card(parent, "🐾 Resultado")
        body.grid_columnconfigure(0, weight=1)

        top_row = tk.Frame(body, bg=CARD)
        top_row.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        top_row.grid_columnconfigure(0, weight=1)

        self.status_chip = tk.Label(
            top_row,
            text="LISTO",
            bg="#20382f",
            fg=TEXT,
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
        )
        self.status_chip.grid(row=0, column=0, sticky="w")

        self.state_label = tk.Label(
            body,
            textvariable=self.state_var,
            bg=CARD,
            fg=TEXT,
            font=("Segoe UI", 11, "bold"),
        )
        self.state_label.grid(row=1, column=0, sticky="w", pady=(0, 6))

        output_caption = tk.Label(
            body, text="Salida", bg=CARD, fg=MUTED, font=("Segoe UI", 9)
        )
        output_caption.grid(row=2, column=0, sticky="w", pady=(0, 2))

        self.output_label = tk.Label(
            body,
            textvariable=self.output_var,
            bg=CARD_2,
            fg=TEXT,
            anchor="w",
            justify="left",
            wraplength=480,
            font=("Consolas", 13, "bold"),
            padx=10,
            pady=8,
        )
        self.output_label.grid(row=3, column=0, sticky="ew", pady=(0, 6))

        error_caption = tk.Label(
            body, text="Detalle", bg=CARD, fg=MUTED, font=("Segoe UI", 9)
        )
        error_caption.grid(row=4, column=0, sticky="w", pady=(0, 2))

        self.error_label = tk.Label(
            body,
            textvariable=self.error_var,
            bg=CARD,
            fg=MUTED,
            justify="left",
            font=("Segoe UI", 9),
            wraplength=480,
        )
        self.error_label.grid(row=5, column=0, sticky="w")

        self.status_strip_label = tk.Label(
            body,
            textvariable=self.status_var,
            bg=CARD,
            fg=ACCENT_2,
            anchor="w",
            justify="left",
            font=("Segoe UI", 9),
            wraplength=480,
        )
        self.status_strip_label.grid(row=6, column=0, sticky="w", pady=(6, 0))
        return card

    def _build_trace_card(self, parent: tk.Widget) -> tk.Frame:
        card, body = self._card(parent, "🐾 Traza de ejecucion")
        body.grid_columnconfigure(0, weight=1)

        self.trace_description_label = tk.Label(
            body,
            text="La traza confirma que el movimiento del grafo coincide con la tabla de transiciones.",
            bg=CARD,
            fg=MUTED,
            justify="left",
            font=("Segoe UI", 9),
            wraplength=480,
        )
        self.trace_description_label.grid(row=0, column=0, sticky="w", pady=(0, 8))

        table_frame = tk.Frame(body, bg=CARD)
        table_frame.grid(row=1, column=0, sticky="ew")
        table_frame.grid_columnconfigure(0, weight=1)

        columns = ("paso", "estado", "lee", "escribe", "siguiente")
        self.trace_table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            style="App.Treeview",
            selectmode="browse",
            height=6,
        )

        headings = {
            "paso": "Paso",
            "estado": "Estado",
            "lee": "Lee",
            "escribe": "Escribe",
            "siguiente": "Siguiente",
        }
        widths = {"paso": 56, "estado": 76, "lee": 64, "escribe": 156, "siguiente": 92}
        for key in columns:
            self.trace_table.heading(key, text=headings[key])
            self.trace_table.column(
                key, width=widths[key], anchor="center", stretch=True
            )

        self.trace_table.grid(row=0, column=0, sticky="ew")
        self.trace_table.tag_configure("row_even", background=CARD)
        self.trace_table.tag_configure("row_odd", background=CARD_2)
        return card

    def _build_phrase_card(self, parent: tk.Widget) -> tk.Frame:
        card, body = self._card(parent, "🐾 Verificador gramatical")
        body.grid_columnconfigure(1, weight=1)

        self.phrase_description_label = tk.Label(
            body,
            text=(
                "Escribe 5 palabras: articulo + sujeto + verbo + complemento + modificador. "
                "El motor valida orden, concordancia y coherencia del complemento."
            ),
            bg=CARD,
            fg=MUTED,
            justify="left",
            font=("Segoe UI", 9),
            wraplength=940,
        )
        self.phrase_description_label.grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )

        input_label = tk.Label(
            body, text="Frase", bg=CARD, fg=TEXT, anchor="w", font=("Segoe UI", 9)
        )
        input_label.grid(row=1, column=0, sticky="w", pady=(0, 4))

        self.phrase_entry = tk.Entry(
            body,
            textvariable=self.phrase_var,
            bg=CARD_2,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=("Consolas", 12),
        )
        self.phrase_entry.grid(row=1, column=1, sticky="ew", pady=(0, 4))

        mode_label = tk.Label(
            body, text="Modo", bg=CARD, fg=TEXT, anchor="w", font=("Segoe UI", 9)
        )
        mode_label.grid(row=2, column=0, sticky="w", pady=(0, 4))

        mode_frame = tk.Frame(body, bg=CARD)
        mode_frame.grid(row=2, column=1, sticky="w", pady=(0, 4))

        tk.Radiobutton(
            mode_frame,
            text="Organizar",
            variable=self.phrase_mode_var,
            value="organizar",
            bg=CARD,
            fg=TEXT,
            selectcolor=CARD_2,
            activebackground=CARD,
            activeforeground=TEXT,
            font=("Segoe UI", 9),
        ).grid(row=0, column=0, padx=(0, 12), sticky="w")
        tk.Radiobutton(
            mode_frame,
            text="Estricto",
            variable=self.phrase_mode_var,
            value="estricto",
            bg=CARD,
            fg=TEXT,
            selectcolor=CARD_2,
            activebackground=CARD,
            activeforeground=TEXT,
            font=("Segoe UI", 9),
        ).grid(row=0, column=1, sticky="w")

        button_row = tk.Frame(body, bg=CARD)
        button_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 6))
        for col in range(4):
            button_row.grid_columnconfigure(col, weight=1)

        self._make_button(
            button_row, "Verificar", self.analyze_phrase, ACCENT, BG
        ).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self._make_button(
            button_row, "Ejemplo real", self.load_real_example, BUTTON, TEXT
        ).grid(row=0, column=1, sticky="ew", padx=3)
        self._make_button(
            button_row, "Recargar TXT", self.reload_lexicons, BUTTON, TEXT
        ).grid(row=0, column=2, sticky="ew", padx=3)
        self._make_button(button_row, "Limpiar", self.clear_phrase, BUTTON, TEXT).grid(
            row=0, column=3, sticky="ew", padx=(3, 0)
        )

        self.phrase_status_box = tk.Label(
            body,
            textvariable=self.phrase_status_var,
            bg=CARD_2,
            fg=ACCENT_2,
            justify="left",
            anchor="w",
            wraplength=940,
            font=("Consolas", 8),
            padx=8,
            pady=6,
        )
        self.phrase_status_box.grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=(0, 4)
        )

        self.phrase_verdict_label = tk.Label(
            body,
            textvariable=self.phrase_verdict_var,
            bg=CARD,
            fg=ACCENT_2,
            justify="left",
            anchor="w",
            font=("Segoe UI", 9),
            wraplength=940,
            padx=8,
            pady=4,
        )
        self.phrase_verdict_label.grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(0, 4)
        )

        self.phrase_output_label = tk.Label(
            body,
            textvariable=self.phrase_output_var,
            bg=CARD,
            fg=TEXT,
            justify="left",
            anchor="w",
            font=("Segoe UI", 9),
            wraplength=940,
        )
        self.phrase_output_label.grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(0, 2)
        )

        self.phrase_error_label = tk.Label(
            body,
            textvariable=self.phrase_error_var,
            bg=CARD,
            fg=MUTED,
            justify="left",
            anchor="w",
            font=("Segoe UI", 8),
            wraplength=940,
        )
        self.phrase_error_label.grid(row=7, column=0, columnspan=2, sticky="w")
        return card

    def _bind_events(self) -> None:
        self.root.bind("<Return>", self._handle_enter)
        self.root.bind("<Escape>", lambda _event: self.root.destroy())
        self.root.bind("<Configure>", self._handle_resize)
        self.numeric_content.bind("<Configure>", self._handle_resize)
        self.graph_canvas.bind("<Configure>", self._draw_graph)
        self.notebook.bind(
            "<<NotebookTabChanged>>",
            lambda _event: self.root.after_idle(self._apply_numeric_layout),
        )

    def _handle_resize(self, _event: tk.Event | None = None) -> None:
        self.root.after_idle(self._apply_numeric_layout)

    def _apply_numeric_layout(self, force: bool = False) -> None:
        width = max(
            self.numeric_content.winfo_width(), self.root.winfo_width() - 80, 960
        )
        mode = "stacked" if width < 1240 else "wide"

        if force or mode != self.numeric_layout_mode:
            self.numeric_layout_mode = mode

            for row in range(3):
                self.numeric_content.grid_rowconfigure(row, weight=0)
            for col in range(2):
                self.numeric_content.grid_columnconfigure(col, weight=0)

            for card in (
                self.input_card,
                self.graph_card,
                self.result_card,
                self.trace_card,
            ):
                card.grid_forget()

            if mode == "wide":
                self.numeric_content.grid_columnconfigure(
                    0, weight=1, uniform="numeric"
                )
                self.numeric_content.grid_columnconfigure(
                    1, weight=1, uniform="numeric"
                )
                self.input_card.grid(
                    row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 8)
                )
                self.graph_card.grid(
                    row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 8)
                )
                self.result_card.grid(
                    row=1, column=0, sticky="nsew", padx=(0, 8), pady=8
                )
                self.trace_card.grid(
                    row=1, column=1, sticky="nsew", padx=(8, 0), pady=8
                )
            else:
                self.numeric_content.grid_columnconfigure(0, weight=1)
                self.input_card.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
                self.graph_card.grid(row=1, column=0, sticky="nsew", pady=8)
                self.result_card.grid(row=2, column=0, sticky="nsew", pady=8)
                self.trace_card.grid(row=3, column=0, sticky="nsew", pady=(8, 0))

        self._update_wraplengths(width)
        self._draw_graph()

    def _update_wraplengths(self, width: int) -> None:
        numeric_wrap = (
            max((width // 2) - 96, 420)
            if self.numeric_layout_mode == "wide"
            else max(width - 140, 420)
        )
        phrase_width = max(
            self.phrase_tab.winfo_width(), self.root.winfo_width() - 80, 960
        )
        phrase_wrap = max(phrase_width - 140, 760)

        self.subtitle_label.configure(
            wraplength=max(self.root.winfo_width() - 120, 760)
        )
        self.input_hint_label.configure(wraplength=numeric_wrap)
        self.mapping_label.configure(wraplength=numeric_wrap)
        self.lexicon_status_label.configure(wraplength=numeric_wrap)
        self.graph_description_label.configure(wraplength=numeric_wrap)
        self.graph_status_label.configure(wraplength=numeric_wrap)
        self.output_label.configure(wraplength=numeric_wrap)
        self.error_label.configure(wraplength=numeric_wrap)
        self.status_strip_label.configure(wraplength=numeric_wrap)
        self.trace_description_label.configure(wraplength=numeric_wrap)
        self.phrase_description_label.configure(wraplength=phrase_wrap)
        self.phrase_status_box.configure(wraplength=phrase_wrap)
        self.phrase_verdict_label.configure(wraplength=phrase_wrap)
        self.phrase_output_label.configure(wraplength=phrase_wrap)
        self.phrase_error_label.configure(wraplength=phrase_wrap)

    def _handle_enter(self, _event: tk.Event | None = None) -> None:
        focus = self.root.focus_get()
        if focus == self.phrase_entry:
            self.analyze_phrase()
            return
        self.run()

    def _make_button(
        self, parent: tk.Widget, text: str, command, bg: str, fg: str
    ) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground="#e0a44c" if bg == ACCENT else BUTTON_ACTIVE,
            activeforeground=BG if bg == ACCENT else TEXT,
            relief="flat",
            bd=0,
            padx=8,
            pady=6,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )

    def reload_lexicons(self, rerun: bool = True) -> None:
        self.machine.reload_vocabulary()
        self.word_engine.reload()
        self._update_vocabulary_view()
        self.lexicon_status_var.set(self._lexicon_status_message())
        self._refresh_phrase_status()
        if not self.current_trace:
            self.graph_status_var.set(
                "TXT recargados. El grafo sigue fijo en 5 estados de proceso."
            )
        if rerun:
            if self.input_var.get().strip():
                self.run()
            if self.phrase_var.get().strip():
                self.analyze_phrase()

    def clear_numeric(self) -> None:
        self._stop_animation()
        self.input_var.set("")
        self.status_var.set("Listo para evaluar")
        self.state_var.set("Estado final: -")
        self.output_var.set("Salida: -")
        self.error_var.set("Error: -")
        self.graph_status_var.set(
            "El grafo espera una secuencia. Recorre q0, q1, q2, q3 y q4 antes de qA."
        )
        self.current_trace = []
        self.graph_step_index = 0
        self.last_numeric_result = None
        self._set_status_chip("LISTO", "#20382f", TEXT)
        self._clear_trace()
        self._draw_graph()
        self.entry.focus_set()

    def clear_phrase(self) -> None:
        self.phrase_var.set("")
        self.phrase_output_var.set("Frase final: -")
        self.phrase_error_var.set("Error: -")
        self._set_phrase_verdict("Veredicto: pendiente de verificacion", None)
        self._refresh_phrase_status()
        self.phrase_entry.focus_set()

    def load_valid_example(self) -> None:
        self.reload_lexicons(rerun=False)
        self.input_var.set("14459")
        self.run()

    def load_real_example(self) -> None:
        try:
            example = self.word_engine.sample_sentence(self.rng)
        except ValueError as exc:
            self.lexicon_status_var.set(str(exc))
            self._set_phrase_verdict("Veredicto: no disponible", None)
            self.phrase_output_var.set("Frase final: -")
            self.phrase_error_var.set(f"Error: {exc}")
            return

        self.notebook.select(self.phrase_tab)
        self.phrase_var.set(example)
        self.analyze_phrase()

    def randomize_words(self) -> None:
        if not self.machine.randomize_vocabulary(self.rng):
            self.lexicon_status_var.set(self._lexicon_status_message())
            self._update_vocabulary_view()
            return
        self._update_vocabulary_view()
        self.lexicon_status_var.set(
            "Vocabulario mezclado. Las categorias siguen igual; solo cambia el orden interno."
        )
        if self.input_var.get().strip():
            self.run()
        else:
            self.status_var.set(
                "Vocabulario mezclado. Ahora evalua una secuencia para ver el nuevo recorrido."
            )

    def generate_random_example(self) -> None:
        if not self.machine.randomize_vocabulary(self.rng):
            self.lexicon_status_var.set(self._lexicon_status_message())
            self._update_vocabulary_view()
            return
        self._update_vocabulary_view()
        self.lexicon_status_var.set("Ejemplo aleatorio generado desde los TXT activos.")
        self.input_var.set(self.machine.generate_random_input(self.rng))
        self.run()

    def copy_graph_dot(self) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(self.machine.graph_dot())
        self.graph_status_var.set(
            "DOT copiado al portapapeles. Ya puedes usarlo en Graphviz o en tu informe."
        )

    def run(self, _event: tk.Event | None = None) -> None:
        self.notebook.select(self.numeric_tab)
        result = self.machine.run(self.input_var.get())
        self._render_result(result)
        return None

    def analyze_phrase(self, _event: tk.Event | None = None) -> None:
        self.notebook.select(self.phrase_tab)
        result = self.word_engine.analyze(
            self.phrase_var.get(),
            mode=self.phrase_mode_var.get() or "organizar",
        )
        self._render_phrase_result(result)
        return None

    def _render_result(self, result) -> None:
        if result.accepted:
            self._set_status_chip("ACEPTADA", SUCCESS_BG, SUCCESS_FG)
            self.status_var.set(
                "La secuencia cumple la estructura articulo + sujeto + verbo + complemento + modificador."
            )
        else:
            self._set_status_chip("ERROR", ERROR_BG, ERROR_FG)
            self.status_var.set(
                "La secuencia rompio una regla de transicion dentro de los 5 estados."
            )

        self.state_var.set(f"Estado final: {result.final_state}")
        self.output_var.set(f"Salida: {result.output}")
        self.error_var.set(f"Error: {result.error or '-'}")
        self._render_trace(result.trace)
        self._load_graph_trace(result)

    def _render_phrase_result(self, result) -> None:
        if result.accepted:
            self.phrase_output_var.set(f"Frase final: {result.ordered_sentence}")
            self.phrase_error_var.set("Error: -")
            self._set_phrase_verdict(
                "Veredicto: frase completa, valida y coherente", True
            )
        else:
            self.phrase_output_var.set(
                f"Frase final: {result.ordered_sentence}"
                if result.ordered_sentence
                else "Frase final: -"
            )
            self.phrase_error_var.set(f"Error: {result.error}")
            self._set_phrase_verdict(
                "Veredicto: revisa orden, vocabulario, concordancia o coherencia del complemento",
                False,
            )
        self._refresh_phrase_status()

    def _refresh_phrase_status(self) -> None:
        self.phrase_status_var.set(self.word_engine.summary())

    def _set_phrase_verdict(self, text: str, accepted: bool | None) -> None:
        self.phrase_verdict_var.set(text)
        if accepted is True:
            self.phrase_verdict_label.configure(bg="#15251d", fg="#94e0b6")
        elif accepted is False:
            self.phrase_verdict_label.configure(bg="#281913", fg="#f2b6ab")
        else:
            self.phrase_verdict_label.configure(bg=CARD, fg=ACCENT_2)

    def _lexicon_status_message(self) -> str:
        if self.machine.vocabulary_error:
            return self.machine.vocabulary_error
        return "Edita los TXT en lexicons/ y usa Recargar TXT para aplicar cambios."

    def _update_vocabulary_view(self) -> None:
        self.vocabulary_var.set(self.machine.vocabulary.summary())

    def _set_status_chip(self, text: str, bg: str, fg: str) -> None:
        self.status_chip.configure(text=text, bg=bg, fg=fg)

    def _clear_trace(self) -> None:
        for item in self.trace_table.get_children():
            self.trace_table.delete(item)

    def _render_trace(self, trace) -> None:
        self._clear_trace()
        for step in trace:
            tag = "row_odd" if step.index % 2 else "row_even"
            self.trace_table.insert(
                "",
                "end",
                values=(
                    step.index,
                    step.state,
                    step.symbol,
                    step.write,
                    step.next_state,
                ),
                tags=(tag,),
            )

    def _load_graph_trace(self, result) -> None:
        self._stop_animation()
        self.current_trace = list(result.trace)
        self.graph_step_index = 0
        self.last_numeric_result = result
        self._update_graph_status()
        self._draw_graph()
        if self.current_trace:
            self.play_graph()

    def play_graph(self) -> None:
        if not self.current_trace:
            message = (
                "No hay recorrido que animar. Evalua una secuencia numerica primero."
            )
            if self.last_numeric_result and self.last_numeric_result.error:
                message = f"Sin recorrido valido. {self.last_numeric_result.error}"
            self.graph_status_var.set(message)
            return

        self.notebook.select(self.numeric_tab)
        self._stop_animation()
        if self.graph_step_index >= len(self.current_trace):
            self.graph_step_index = 0
            self._update_graph_status()
            self._draw_graph()
        self.animation_job = self.root.after(420, self._play_next_step)

    def _play_next_step(self) -> None:
        self.animation_job = None
        if self.graph_step_index < len(self.current_trace):
            self.graph_step_index += 1
            self._update_graph_status()
            self._draw_graph()
            if self.graph_step_index < len(self.current_trace):
                self.animation_job = self.root.after(760, self._play_next_step)

    def advance_graph_step(self) -> None:
        if not self.current_trace:
            self.graph_status_var.set(
                "No hay pasos para avanzar. Evalua una secuencia primero."
            )
            return

        self.notebook.select(self.numeric_tab)
        self._stop_animation()
        if self.graph_step_index < len(self.current_trace):
            self.graph_step_index += 1
        self._update_graph_status()
        self._draw_graph()

    def reset_graph(self) -> None:
        self._stop_animation()
        self.graph_step_index = 0
        self._update_graph_status()
        self._draw_graph()

    def _stop_animation(self) -> None:
        if self.animation_job is not None:
            self.root.after_cancel(self.animation_job)
            self.animation_job = None

    def _update_graph_status(self) -> None:
        if not self.current_trace:
            if self.last_numeric_result and self.last_numeric_result.error:
                self.graph_status_var.set(
                    f"Sin recorrido: {self.last_numeric_result.error}"
                )
            else:
                self.graph_status_var.set(
                    "El grafo espera una secuencia. Recorre q0, q1, q2, q3 y q4 antes de qA."
                )
            return

        if self.graph_step_index == 0:
            self.graph_status_var.set(
                f"Inicio en q0. Recorrido preparado con {len(self.current_trace)} paso(s)."
            )
            return

        step = self.current_trace[self.graph_step_index - 1]
        message = (
            f"Paso {self.graph_step_index}/{len(self.current_trace)}: "
            f"{step.state} --{step.symbol}--> {step.next_state}; escribe {step.write}."
        )
        if self.graph_step_index == len(self.current_trace):
            if self.last_numeric_result and self.last_numeric_result.accepted:
                message += " Recorrido completo hasta qA."
            elif self.last_numeric_result and self.last_numeric_result.error:
                message += f" Recorrido detenido: {self.last_numeric_result.error}"
        self.graph_status_var.set(message)

    def _draw_graph(self, _event: tk.Event | None = None) -> None:
        if not hasattr(self, "graph_canvas"):
            return

        width = self.graph_canvas.winfo_width()
        height = self.graph_canvas.winfo_height()

        if width <= 2 or height <= 2:
            return

        canvas = self.graph_canvas
        canvas.delete("all")

        # Adaptive sizing based on canvas dimensions
        radius = max(15, min(30, int(height * 0.08)))
        
        # Calculate margins and spacing
        margin_left = max(40, int(width * 0.05))
        margin_right = max(40, int(width * 0.05))
        margin_top = max(40, int(height * 0.1))
        margin_bottom = max(40, int(height * 0.15))
        
        usable_width = width - margin_left - margin_right
        usable_height = height - margin_top - margin_bottom
        
        # Horizontal spacing for 5 main nodes (q0, q1, q2, q3, q4)
        horizontal_spacing = usable_width / 5
        
        nodes = ("q0", "q1", "q2", "q3", "q4", "qA", "qE")

        # Calculate positions dynamically
        q_y = margin_top + usable_height // 2
        vertical_offset = max(60, int(usable_height * 0.3))
        
        positions = {
            "q0": (margin_left + 0.5 * horizontal_spacing, q_y),
            "q1": (margin_left + 1.5 * horizontal_spacing, q_y),
            "q2": (margin_left + 2.5 * horizontal_spacing, q_y),
            "q3": (margin_left + 3.5 * horizontal_spacing, q_y),
            "q4": (margin_left + 4.5 * horizontal_spacing, q_y),
            "qA": (margin_left + usable_width * 0.95, q_y - vertical_offset),
            "qE": (margin_left + usable_width * 0.95, q_y + vertical_offset),
        }

        transitions = [
            ("q0", "q1", "0 / El"),
            ("q0", "q1", "1 / La"),
            ("q0", "q1", "2 / Un"),
            ("q0", "qE", "3-9 / Error"),
            ("q1", "q2", "3 / sol"),
            ("q1", "q2", "4 / luna"),
            ("q1", "q2", "5 / perro"),
            ("q1", "q2", "6 / gato"),
            ("q1", "qE", "0-2,7-9 / Error"),
            ("q2", "q3", "0 / duerme"),
            ("q2", "q3", "1 / salta"),
            ("q2", "q3", "2 / come"),
            ("q2", "q3", "3 / canta"),
            ("q2", "q3", "4 / corre"),
            ("q2", "q3", "5 / bebe"),
            ("q2", "qE", "6-9 / Error"),
            ("q3", "q4", "0 / comp1"),
            ("q3", "q4", "1 / comp2"),
            ("q3", "q4", "2 / comp3"),
            ("q3", "q4", "3 / comp4"),
            ("q3", "q4", "4 / comp5"),
            ("q3", "q4", "5 / comp6"),
            ("q3", "qE", "6-9 / Error"),
            ("q4", "qA", "6 / silencioso"),
            ("q4", "qA", "7 / brillante"),
            ("q4", "qA", "8 / ruidosamente"),
            ("q4", "qA", "9 / felizmente"),
            ("q4", "qE", "0-5 / Error"),
        ]


        grouped_edges = defaultdict(list)

        for source, target, label in transitions:
            grouped_edges[(source, target)].append(label)

        visited_nodes = {"q0"}
        current_state = "q0"

        if self.current_trace and self.graph_step_index > 0:
            for index in range(self.graph_step_index):
                step = self.current_trace[index]
                visited_nodes.add(step.next_state)

            current_state = self.current_trace[self.graph_step_index - 1].next_state

        start_x = margin_left * 0.3
        start_y = positions["q0"][1]

        canvas.create_oval(
            start_x - 4,
            start_y - 4,
            start_x + 4,
            start_y + 4,
            fill=ACCENT,
            outline=ACCENT,
        )

        q0x, q0y = positions["q0"]

        canvas.create_line(
            start_x + 4,
            start_y,
            q0x - radius,
            q0y,
            fill=ACCENT,
            width=max(1, int(radius * 0.08)),
            arrow=tk.LAST,
        )

        for (source, target), labels in grouped_edges.items():
            x1, y1 = positions[source]
            x2, y2 = positions[target]

            edge_color = BORDER
            edge_width = max(1, int(radius * 0.08))
            
            # Define offsets early for use in curve calculations
            label_offset_y = max(35, int(usable_height * 0.1))
            label_offset_qa = max(50, int(vertical_offset * 0.5))

            if source in visited_nodes and target in visited_nodes:
                edge_color = ACCENT_2

            if current_state == source:
                edge_color = ACCENT
                edge_width = max(2, int(radius * 0.12))

            if target == "qA":
                mid_x = (x1 + x2) / 2
                mid_y = y1 - label_offset_qa * 2

                canvas.create_line(
                    x1,
                    y1,
                    mid_x,
                    mid_y,
                    x2,
                    y2,
                    smooth=True,
                    splinesteps=30,
                    fill=edge_color,
                    width=edge_width,
                    arrow=tk.LAST,
                )

            elif target == "qE":
                mid_x = (x1 + x2) / 2
                mid_y = y1 + label_offset_qa * 2

                canvas.create_line(
                    x1,
                    y1,
                    mid_x,
                    mid_y,
                    x2,
                    y2,
                    smooth=True,
                    splinesteps=30,
                    fill=edge_color,
                    width=edge_width,
                    arrow=tk.LAST,
                )

            else:
                canvas.create_line(
                    x1 + radius,
                    y1,
                    x2 - radius,
                    y2,
                    fill=edge_color,
                    width=edge_width,
                    arrow=tk.LAST,
                )

            label_text = "\n".join(labels)

            label_x = (x1 + x2) / 2
            label_y = (y1 + y2) / 2

            if target == "qA":
                label_y -= label_offset_qa

            elif target == "qE":
                label_y += label_offset_qa

            else:
                label_y -= label_offset_y

            canvas.create_text(
                label_x,
                label_y,
                text=label_text,
                fill=TEXT if edge_color == ACCENT else MUTED,
                justify="center",
                font=("Consolas", max(7, int(radius * 0.4)), "bold"),
            )

        for node in nodes:
            x, y = positions[node]
            
            node_width = max(1, int(radius * 0.1))
            active_width = max(2, int(radius * 0.15))

            if node == current_state:
                if node == "qA":
                    fill = SUCCESS_BG
                    outline = ACCENT

                elif node == "qE":
                    fill = "#4a1b1b"
                    outline = "#ff6b6b"

                else:
                    fill = SUCCESS_BG
                    outline = ACCENT

                width_px = active_width

            elif node == "qA":
                fill = "#15251d"
                outline = "#7fd9a7"
                width_px = node_width

            elif node == "qE":
                fill = "#2b1515"
                outline = "#ff6b6b"
                width_px = node_width

            elif node in visited_nodes:
                fill = BUTTON
                outline = ACCENT_2
                width_px = node_width

            else:
                fill = CARD_2
                outline = BORDER
                width_px = node_width

            canvas.create_oval(
                x - radius,
                y - radius,
                x + radius,
                y + radius,
                fill=fill,
                outline=outline,
                width=width_px,
            )

            if node == "qA":
                inner_offset = max(3, int(radius * 0.2))
                canvas.create_oval(
                    x - radius + inner_offset,
                    y - radius + inner_offset,
                    x + radius - inner_offset,
                    y + radius - inner_offset,
                    outline=outline,
                    width=node_width,
                )

            canvas.create_text(
                x,
                y,
                text=node,
                fill=TEXT,
                font=("Consolas", max(10, int(radius * 0.7)), "bold"),
            )

        legend_y = height - 20
        legend_box_size = 8
        
        # Legend items: Estado actual
        legend_x1 = 20
        canvas.create_rectangle(
            legend_x1,
            legend_y - legend_box_size,
            legend_x1 + 16,
            legend_y + legend_box_size,
            fill=ACCENT,
            outline="",
        )

        canvas.create_text(
            legend_x1 + 25,
            legend_y,
            text="Estado actual",
            fill=MUTED,
            anchor="w",
            font=("Segoe UI", 8),
        )

        # Legend items: Estados recorridos
        legend_x2 = legend_x1 + 180
        canvas.create_rectangle(
            legend_x2,
            legend_y - legend_box_size,
            legend_x2 + 16,
            legend_y + legend_box_size,
            fill=ACCENT_2,
            outline="",
        )

        canvas.create_text(
            legend_x2 + 25,
            legend_y,
            text="Estados recorridos",
            fill=MUTED,
            anchor="w",
            font=("Segoe UI", 8),
        )

        # Legend items: Error
        legend_x3 = legend_x2 + 210
        canvas.create_rectangle(
            legend_x3,
            legend_y - legend_box_size,
            legend_x3 + 16,
            legend_y + legend_box_size,
            fill="#ff6b6b",
            outline="",
        )

        canvas.create_text(
            legend_x3 + 25,
            legend_y,
            text="Estado de error qE",
            fill=MUTED,
            anchor="w",
            font=("Segoe UI", 8),
        )


def launch_gui(
    initial_input: str = "",
    initial_phrase: str = "",
    initial_phrase_mode: str = "organizar",
    lexicons_dir: str | None = None,
) -> None:
    root = tk.Tk()
    OraculoNumericoApp(
        root,
        initial_input=initial_input,
        initial_phrase=initial_phrase,
        initial_phrase_mode=initial_phrase_mode,
        lexicons_dir=lexicons_dir,
    )
    root.mainloop()


if __name__ == "__main__":
    launch_gui()
