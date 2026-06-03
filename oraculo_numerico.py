from __future__ import annotations

import random
from dataclasses import dataclass

from word_grammar import LexiconData, LexiconStore, sentence_case


REQUIRED_COUNTS = {
    "articles": 3,
    "subjects": 4,
    "verbs": 6,
    "complements": 6,
    "modifiers": 4,
}


def _take_required(values: tuple[str, ...], amount: int, label: str) -> tuple[str, ...]:
    if len(values) < amount:
        raise ValueError(
            f"El archivo {label}.txt debe tener al menos {amount} palabras."
        )
    return tuple(values[:amount])


@dataclass(frozen=True)
class Vocabulary:
    articles: tuple[str, ...]
    subjects: tuple[str, ...]
    verbs: tuple[str, ...]
    complements: tuple[str, ...]
    modifiers: tuple[str, ...]

    @classmethod
    def empty(cls) -> "Vocabulary":
        return cls(articles=(), subjects=(), verbs=(), complements=(), modifiers=())

    @classmethod
    def from_lexicon_data(cls, lexicon: LexiconData) -> "Vocabulary":
        return cls(
            articles=_take_required(lexicon.articles, REQUIRED_COUNTS["articles"], "articulos"),
            subjects=_take_required(lexicon.subjects, REQUIRED_COUNTS["subjects"], "sujetos"),
            verbs=_take_required(lexicon.verbs, REQUIRED_COUNTS["verbs"], "verbos"),
            complements=_take_required(
                lexicon.complements, REQUIRED_COUNTS["complements"], "complementos"
            ),
            modifiers=_take_required(
                lexicon.modifiers, REQUIRED_COUNTS["modifiers"], "modificadores"
            ),
        )

    @classmethod
    def randomized(
        cls,
        rng: random.Random | None = None,
        source: "Vocabulary" | None = None,
    ) -> "Vocabulary":
        if source is None or source.is_empty():
            raise ValueError("Se requiere un vocabulario cargado desde los TXT.")

        rng = rng or random.SystemRandom()
        return cls(
            articles=tuple(rng.sample(source.articles, len(source.articles))),
            subjects=tuple(rng.sample(source.subjects, len(source.subjects))),
            verbs=tuple(rng.sample(source.verbs, len(source.verbs))),
            complements=tuple(rng.sample(source.complements, len(source.complements))),
            modifiers=tuple(rng.sample(source.modifiers, len(source.modifiers))),
        )

    def is_empty(self) -> bool:
        return not any((self.articles, self.subjects, self.verbs, self.complements, self.modifiers))

    def word(self, category: str, index: int) -> str:
        words = getattr(self, category, None)
        if words is None:
            raise KeyError(f"Categoria desconocida: {category}")
        try:
            return words[index]
        except IndexError as exc:
            raise KeyError(f"Indice fuera de rango para {category}: {index}") from exc

    def summary(self) -> str:
        if self.is_empty():
            return "Debe ingresar un vocabulario en los archivos TXT."
        return "\n".join(
            [
                f"q0 Articulos (0-2): [{', '.join(self.articles)}]",
                f"q1 Sujetos (3-6): [{', '.join(self.subjects)}]",
                f"q2 Verbos (0-5): [{', '.join(self.verbs)}]",
                f"q3 Complementos (0-5): [{', '.join(self.complements)}]",
                f"q4 Modificadores (6-9): [{', '.join(self.modifiers)}]",
            ]
        )


@dataclass(frozen=True)
class GraphEdge:
    source: str
    target: str
    label: str


@dataclass(frozen=True)
class Transition:
    category: str
    index: int
    next_state: str


@dataclass(frozen=True)
class Step:
    index: int
    state: str
    symbol: str
    write: str
    next_state: str


@dataclass(frozen=True)
class RunResult:
    cleaned_input: str
    output: str
    accepted: bool
    final_state: str
    error: str | None
    trace: list[Step]


class OraculoNumerico:
    """Maquina educativa basada en la propuesta del documento."""

    VALID_DIGITS = set("0123456789")
    PROCESSING_STATES = ("q0", "q1", "q2", "q3", "q4")
    ACCEPT_STATE = "qA"

    TRANSITIONS: dict[str, dict[str, Transition]] = {
        "q0": {
            "0": Transition("articles", 0, "q1"),
            "1": Transition("articles", 1, "q1"),
            "2": Transition("articles", 2, "q1"),
        },
        "q1": {
            "3": Transition("subjects", 0, "q2"),
            "4": Transition("subjects", 1, "q2"),
            "5": Transition("subjects", 2, "q2"),
            "6": Transition("subjects", 3, "q2"),
        },
        "q2": {
            "0": Transition("verbs", 0, "q3"),
            "1": Transition("verbs", 1, "q3"),
            "2": Transition("verbs", 2, "q3"),
            "3": Transition("verbs", 3, "q3"),
            "4": Transition("verbs", 4, "q3"),
            "5": Transition("verbs", 5, "q3"),
        },
        "q3": {
            "0": Transition("complements", 0, "q4"),
            "1": Transition("complements", 1, "q4"),
            "2": Transition("complements", 2, "q4"),
            "3": Transition("complements", 3, "q4"),
            "4": Transition("complements", 4, "q4"),
            "5": Transition("complements", 5, "q4"),
        },
        "q4": {
            "6": Transition("modifiers", 0, "qA"),
            "7": Transition("modifiers", 1, "qA"),
            "8": Transition("modifiers", 2, "qA"),
            "9": Transition("modifiers", 3, "qA"),
        },
    }

    EXPECTATIONS = {
        "q0": "articulo (0, 1, 2)",
        "q1": "sujeto (3, 4, 5, 6)",
        "q2": "verbo (0, 1, 2, 3, 4, 5)",
        "q3": "complemento (0, 1, 2, 3, 4, 5)",
        "q4": "modificador final (6, 7, 8, 9)",
        "qA": "la frase ya estaba completa",
    }

    def __init__(self, store: LexiconStore | None = None) -> None:
        self.store = store or LexiconStore()
        self.vocabulary = Vocabulary.empty()
        self.vocabulary_error = ""
        self.reload_vocabulary()

    def reload_vocabulary(self) -> bool:
        lexicon = self.store.load()
        if lexicon.is_empty():
            self.vocabulary = Vocabulary.empty()
            self.vocabulary_error = "Debe ingresar un vocabulario en los archivos TXT."
            return False

        try:
            self.vocabulary = Vocabulary.from_lexicon_data(lexicon)
        except ValueError as exc:
            self.vocabulary = Vocabulary.empty()
            self.vocabulary_error = str(exc)
            return False

        self.vocabulary_error = ""
        return True

    def randomize_vocabulary(self, rng: random.Random | None = None) -> bool:
        if self.vocabulary.is_empty() and not self.reload_vocabulary():
            return False

        self.vocabulary = Vocabulary.randomized(rng, self.vocabulary)
        return True

    def clean_input(self, raw_input: str) -> str:
        cleaned: list[str] = []
        for char in raw_input.strip():
            if char in self.VALID_DIGITS:
                cleaned.append(char)
                continue
            if char.isspace():
                continue
            raise ValueError(
                f"Caracter no permitido: {char!r}. Usa solo digitos del 0 al 9."
            )
        return "".join(cleaned)

    def run(self, raw_input: str) -> RunResult:
        try:
            tape = self.clean_input(raw_input)
        except ValueError as exc:
            return RunResult(
                cleaned_input="",
                output="XXX",
                accepted=False,
                final_state="qE",
                error=str(exc),
                trace=[],
            )

        if self.vocabulary_error:
            return RunResult(
                cleaned_input=tape,
                output="XXX",
                accepted=False,
                final_state="qE",
                error=self.vocabulary_error,
                trace=[],
            )

        output_words: list[str] = []
        trace: list[Step] = []
        state = "q0"

        # La validacion avanza simbolo por simbolo siguiendo la tabla del documento.
        for index, symbol in enumerate(tape, start=1):
            transition = self.TRANSITIONS.get(state, {}).get(symbol)
            if transition is None:
                reason = self._build_error_message(state, symbol)
                return RunResult(
                    cleaned_input=tape,
                    output=self._format_output(output_words, error=True),
                    accepted=False,
                    final_state="qE",
                    error=reason,
                    trace=trace,
                )

            word = self.vocabulary.word(transition.category, transition.index)
            trace.append(
                Step(
                    index=index,
                    state=state,
                    symbol=symbol,
                    write=word,
                    next_state=transition.next_state,
                )
            )
            output_words.append(word)
            state = transition.next_state

        if state != "qA":
            reason = self._build_error_message(state, None)
            return RunResult(
                cleaned_input=tape,
                output=self._format_output(output_words, error=True),
                accepted=False,
                final_state="qE",
                error=reason,
                trace=trace,
            )

        return RunResult(
            cleaned_input=tape,
            output=self._format_output(output_words, error=False),
            accepted=True,
            final_state="qA",
            error=None,
            trace=trace,
        )

    def generate_random_input(self, rng: random.Random | None = None) -> str:
        rng = rng or random.SystemRandom()
        choices = []
        for state in self.PROCESSING_STATES:
            choices.append(rng.choice(tuple(self.TRANSITIONS[state].keys())))
        return "".join(choices)

    def graph_edges(self) -> tuple[GraphEdge, ...]:
        return (
            GraphEdge("q0", "q1", "0-2 / articulo"),
            GraphEdge("q1", "q2", "3-6 / sujeto"),
            GraphEdge("q2", "q3", "0-5 / verbo"),
            GraphEdge("q3", "q4", "0-5 / complemento"),
            GraphEdge("q4", "qA", "6-9 / modificador"),
        )

    def graph_overview(self) -> str:
        return (
            "La maquina usa 5 estados de procesamiento: q0, q1, q2, q3 y q4. "
            "Despues pasa al estado final qA."
        )

    def graph_dot(self) -> str:
        lines = [
            "digraph OraculoNumerico {",
            "    rankdir=LR;",
            '    node [shape=circle, fontname="Consolas"];',
            '    start [shape=point, label=""];',
            "    qA [shape=doublecircle];",
            "    start -> q0;",
        ]
        for edge in self.graph_edges():
            lines.append(
                f'    {edge.source} -> {edge.target} [label="{edge.label}"];'
            )
        lines.append("}")
        return "\n".join(lines)

    def _format_output(self, words: list[str], error: bool) -> str:
        if error:
            return sentence_case([*words, "XXX"]) if words else "XXX"
        return sentence_case(words)

    def _build_error_message(self, state: str, symbol: str | None) -> str:
        expectation = self.EXPECTATIONS.get(state, "una secuencia valida")
        if symbol is None:
            return f"Entrada incompleta: se esperaba {expectation}."
        if state == "qA":
            return "La frase ya estaba completa. No se permiten mas digitos."
        return f"Se esperaba {expectation}, pero se leyo {symbol!r}."
