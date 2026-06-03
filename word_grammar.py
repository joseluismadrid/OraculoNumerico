from __future__ import annotations

import random
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


BOUNDARY_PUNCTUATION = " \t\r\n\"'“”‘’.,;:!?¡¿()[]{}<>«»"
GRAMMAR_ORDER = ("articles", "subjects", "verbs", "complements", "modifiers")
CATEGORY_LABELS = {
    "articles": "articulo",
    "subjects": "sujeto",
    "verbs": "verbo",
    "complements": "complemento",
    "modifiers": "modificador",
}
ARTICLE_AGREEMENT = {
    "el": ("sg", "m"),
    "la": ("sg", "f"),
    "los": ("pl", "m"),
    "las": ("pl", "f"),
    "un": ("sg", "m"),
    "una": ("sg", "f"),
    "unos": ("pl", "m"),
    "unas": ("pl", "f"),
}


@dataclass(frozen=True)
class LexiconData:
    articles: tuple[str, ...] = ()
    subjects: tuple[str, ...] = ()
    verbs: tuple[str, ...] = ()
    complements: tuple[str, ...] = ()
    modifiers: tuple[str, ...] = ()
    reglas_semanticas: tuple[tuple[str, str], ...] = ()

    @classmethod
    def empty(cls) -> "LexiconData":
        return cls()

    def is_empty(self) -> bool:
        return not any((self.articles, self.subjects, self.verbs, self.complements, self.modifiers))

    def missing_categories(self) -> list[str]:
        return [category for category in GRAMMAR_ORDER if not getattr(self, category)]

    def counts(self) -> dict[str, int]:
        return {category: len(getattr(self, category)) for category in GRAMMAR_ORDER + ("reglas_semanticas",)}

    def summary(self) -> str:
        counts = self.counts()
        if self.is_empty():
            return "Debe ingresar un vocabulario en los archivos TXT."
        return (
            f"Se cargaron los siguientes léxicos: "
            f"{counts['articles']} artículos, "
            f"{counts['subjects']} sujetos, "
            f"{counts['verbs']} verbos, "
            f"{counts['complements']} complementos, "
            f"{counts['modifiers']} modificadores y "
            f"{counts['reglas_semanticas']} reglas semánticas."
        )


class LexiconStore:
    FILE_NAMES = {
        "articles": "articulos.txt",
        "subjects": "sujetos.txt",
        "verbs": "verbos.txt",
        "complements": "complementos.txt",
        "modifiers": "modificadores.txt",
        "reglas_semanticas": "reglas_semanticas.txt",
    }

    def __init__(self, base_dir: str | Path | None = None) -> None:
        self.base_dir = Path(base_dir) if base_dir is not None else Path(__file__).resolve().parent / "lexicons"

    def path_for(self, category: str) -> Path:
        if category not in self.FILE_NAMES:
            raise KeyError(f"Categoria desconocida: {category}")
        return self.base_dir / self.FILE_NAMES[category]

    def load(self) -> LexiconData:
        return LexiconData(
            articles=self._read_category("articles"),
            subjects=self._read_category("subjects"),
            verbs=self._read_category("verbs"),
            complements=self._read_category("complements"),
            modifiers=self._read_category("modifiers"),
            reglas_semanticas=self._read_reglas(),
        )

    def _read_category(self, category: str) -> tuple[str, ...]:
        path = self.path_for(category)
        if not path.exists():
            return ()

        entries: list[str] = []
        seen: set[str] = set()
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            normalized = normalize_lookup(line)
            if normalized in seen:
                continue
            seen.add(normalized)
            entries.append(line)
        return tuple(entries)

    def _read_reglas(self) -> tuple[tuple[str, str], ...]:
        path = self.path_for("reglas_semanticas")
        if not path.exists():
            return ()

        reglas: list[tuple[str, str]] = []
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if ":" in line:
                verbo, complemento = line.split(":", 1)
                reglas.append((normalize_lookup(verbo.strip()), normalize_lookup(complemento.strip())))
        return tuple(reglas)

@dataclass(frozen=True)
class WordTraceStep:
    index: int
    token: str
    normalized: str
    category: str
    status: str


@dataclass(frozen=True)
class WordGrammarResult:
    raw_input: str
    tokens: tuple[str, ...]
    mode: str
    accepted: bool
    ordered_sentence: str
    error: str | None
    trace: list[WordTraceStep]


def normalize_lookup(text: str) -> str:
    value = unicodedata.normalize("NFC", text).strip()
    value = value.strip(BOUNDARY_PUNCTUATION)
    return value.casefold()


def tokenize_sentence(raw_input: str) -> list[str]:
    tokens: list[str] = []
    for fragment in re.split(r"\s+", raw_input.strip()):
        cleaned = fragment.strip(BOUNDARY_PUNCTUATION)
        if cleaned:
            tokens.append(cleaned)
    return tokens


def sentence_case(tokens: Iterable[str]) -> str:
    parts = [token for token in tokens if token]
    if not parts:
        return ""
    sentence = " ".join(parts)
    return sentence[0].upper() + sentence[1:]


def _clean_original(text: str) -> str:
    return unicodedata.normalize("NFC", text).strip().strip(BOUNDARY_PUNCTUATION)


def _article_profile(token: str) -> tuple[str | None, str | None]:
    return ARTICLE_AGREEMENT.get(normalize_lookup(token), (None, None))


def _subject_profile(token: str) -> tuple[str | None, str | None]:
    cleaned = _clean_original(token)
    normalized = normalize_lookup(token)
    if not cleaned:
        return None, None

    if cleaned[0].isupper():
        number = "sg"
    elif normalized.endswith(("as", "os", "es")) and len(normalized) > 3:
        number = "pl"
    elif normalized.endswith("s") and len(normalized) > 3:
        number = "pl"
    else:
        number = "sg"

    if normalized.endswith(("a", "as")):
        gender = "f"
    elif normalized.endswith(("o", "os")):
        gender = "m"
    else:
        gender = None

    return number, gender


def _semantic_rule_key(verb: str, complement: str) -> tuple[str, str]:
    return normalize_lookup(verb), normalize_lookup(complement)


class WordGrammarEngine:
    def __init__(self, store: LexiconStore | None = None) -> None:
        self.store = store or LexiconStore()
        self.lexicon = LexiconData.empty()
        self.index: dict[str, tuple[str, ...]] = {}
        self.reload()

    def reload(self) -> LexiconData:
        self.lexicon = self.store.load()
        self.index = self._build_index(self.lexicon)
        return self.lexicon

    def is_ready(self) -> bool:
        return not self.lexicon.is_empty()

    def summary(self) -> str:
        missing = self.lexicon.missing_categories()
        if missing:
            file_list = ", ".join(f"{category}.txt" for category in missing)
            return f"Debe ingresar un vocabulario en: {file_list}."
        return self.lexicon.summary()

    def sample_sentence(self, rng: random.Random | None = None) -> str:
        if not self.is_ready():
            raise ValueError("Debe ingresar un vocabulario en los archivos TXT.")

        missing = self.lexicon.missing_categories()
        if missing:
            file_list = ", ".join(f"{category}.txt" for category in missing)
            raise ValueError(f"Debe ingresar un vocabulario en: {file_list}.")

        rng = rng or random.SystemRandom()
        subject = rng.choice(self.lexicon.subjects)
        verb, complement = self._pick_coherent_verb_and_complement(subject, rng)
        tokens = [
            self._article_for_subject(subject, rng),
            subject,
            verb,
            complement,
            rng.choice(self.lexicon.modifiers),
        ]
        return sentence_case(tokens)

    def analyze(self, raw_input: str, mode: str = "organizar") -> WordGrammarResult:
        if not self.is_ready():
            return WordGrammarResult(
                raw_input=raw_input,
                tokens=tuple(),
                mode=mode,
                accepted=False,
                ordered_sentence="",
                error="Debe ingresar un vocabulario en los archivos TXT.",
                trace=[],
            )

        missing = self.lexicon.missing_categories()
        if missing:
            file_list = ", ".join(f"{category}.txt" for category in missing)
            return WordGrammarResult(
                raw_input=raw_input,
                tokens=tuple(),
                mode=mode,
                accepted=False,
                ordered_sentence="",
                error=f"Debe ingresar un vocabulario en: {file_list}.",
                trace=[],
            )

        tokens = tokenize_sentence(raw_input)
        if not tokens:
            return WordGrammarResult(
                raw_input=raw_input,
                tokens=tuple(),
                mode=mode,
                accepted=False,
                ordered_sentence="",
                error="Debe ingresar una frase de 5 palabras.",
                trace=[],
            )

        if len(tokens) != 5:
            return WordGrammarResult(
                raw_input=raw_input,
                tokens=tuple(tokens),
                mode=mode,
                accepted=False,
                ordered_sentence="",
                error="La gramatica requiere exactamente 5 palabras: articulo, sujeto, verbo, complemento y modificador.",
                trace=[],
            )

        normalized_tokens = [normalize_lookup(token) for token in tokens]
        trace: list[WordTraceStep] = []
        assignment: dict[str, str] = {}

        if mode == "estricto":
            for index, (token, expected_category, normalized) in enumerate(
                zip(tokens, GRAMMAR_ORDER, normalized_tokens),
                start=1,
            ):
                categories = self._categories_for(normalized)
                if not categories:
                    return self._unknown_token_result(raw_input, tokens, mode, trace, index, token, normalized)
                if expected_category not in categories:
                    trace.append(
                        WordTraceStep(
                            index=index,
                            token=token,
                            normalized=normalized,
                            category=categories[0] if categories else "desconocido",
                            status="mismatch",
                        )
                    )
                    actual = ", ".join(CATEGORY_LABELS[category] for category in categories)
                    expected = CATEGORY_LABELS[expected_category]
                    return WordGrammarResult(
                        raw_input=raw_input,
                        tokens=tuple(tokens),
                        mode=mode,
                        accepted=False,
                        ordered_sentence="",
                        error=f"En la posicion {index} se esperaba {expected}, pero se encontro {actual or 'desconocido'}.",
                        trace=trace,
                    )

                trace.append(
                    WordTraceStep(
                        index=index,
                        token=token,
                        normalized=normalized,
                        category=expected_category,
                        status="correcto",
                    )
                )
                assignment[expected_category] = token

            ordered_tokens = [assignment[category] for category in GRAMMAR_ORDER]
            coherence_error = self._validate_coherence(raw_input, tokens, mode, ordered_tokens, trace)
            if coherence_error is not None:
                return coherence_error
            return WordGrammarResult(
                raw_input=raw_input,
                tokens=tuple(tokens),
                mode=mode,
                accepted=True,
                ordered_sentence=sentence_case(ordered_tokens),
                error=None,
                trace=trace,
            )

        if mode == "organizar":
            for index, (token, normalized) in enumerate(zip(tokens, normalized_tokens), start=1):
                categories = self._categories_for(normalized)
                if not categories:
                    return self._unknown_token_result(raw_input, tokens, mode, trace, index, token, normalized)
                if len(categories) > 1:
                    trace.append(
                        WordTraceStep(
                            index=index,
                            token=token,
                            normalized=normalized,
                            category="ambigua",
                            status="ambigua",
                        )
                    )
                    readable = ", ".join(CATEGORY_LABELS[category] for category in categories)
                    return WordGrammarResult(
                        raw_input=raw_input,
                        tokens=tuple(tokens),
                        mode=mode,
                        accepted=False,
                        ordered_sentence="",
                        error=f"La palabra {token!r} es ambigua y coincide con: {readable}.",
                        trace=trace,
                    )

                category = categories[0]
                if category in assignment:
                    trace.append(
                        WordTraceStep(
                            index=index,
                            token=token,
                            normalized=normalized,
                            category=category,
                            status="duplicado",
                        )
                    )
                    return WordGrammarResult(
                        raw_input=raw_input,
                        tokens=tuple(tokens),
                        mode=mode,
                        accepted=False,
                        ordered_sentence="",
                        error=f"Hay mas de una palabra para la categoria {CATEGORY_LABELS[category]}.",
                        trace=trace,
                    )

                assignment[category] = token
                trace.append(
                    WordTraceStep(
                        index=index,
                        token=token,
                        normalized=normalized,
                        category=category,
                        status="clasificado",
                    )
                )

            missing_categories = [category for category in GRAMMAR_ORDER if category not in assignment]
            if missing_categories:
                expected = ", ".join(CATEGORY_LABELS[category] for category in missing_categories)
                return WordGrammarResult(
                    raw_input=raw_input,
                    tokens=tuple(tokens),
                    mode=mode,
                    accepted=False,
                    ordered_sentence="",
                    error=f"Faltan palabras para: {expected}.",
                    trace=trace,
                )

            ordered_tokens = [assignment[category] for category in GRAMMAR_ORDER]
            coherence_error = self._validate_coherence(raw_input, tokens, mode, ordered_tokens, trace)
            if coherence_error is not None:
                return coherence_error
            return WordGrammarResult(
                raw_input=raw_input,
                tokens=tuple(tokens),
                mode=mode,
                accepted=True,
                ordered_sentence=sentence_case(ordered_tokens),
                error=None,
                trace=trace,
            )

        return WordGrammarResult(
            raw_input=raw_input,
            tokens=tuple(tokens),
            mode=mode,
            accepted=False,
            ordered_sentence="",
            error="Modo desconocido. Usa 'estricto' u 'organizar'.",
            trace=trace,
        )

    def _build_index(self, lexicon: LexiconData) -> dict[str, tuple[str, ...]]:
        builder: dict[str, list[str]] = defaultdict(list)
        for category in GRAMMAR_ORDER:
            for entry in getattr(lexicon, category):
                normalized = normalize_lookup(entry)
                if category not in builder[normalized]:
                    builder[normalized].append(category)

        return {token: tuple(categories) for token, categories in builder.items()}

    def _categories_for(self, normalized_token: str) -> tuple[str, ...]:
        return self.index.get(normalized_token, ())

    def _unknown_token_result(
        self,
        raw_input: str,
        tokens: list[str],
        mode: str,
        trace: list[WordTraceStep],
        index: int,
        token: str,
        normalized: str,
    ) -> WordGrammarResult:
        return WordGrammarResult(
            raw_input=raw_input,
            tokens=tuple(tokens),
            mode=mode,
            accepted=False,
            ordered_sentence="",
            error=f"La palabra {token!r} no esta en el vocabulario activo.",
            trace=trace
            + [
                WordTraceStep(
                    index=index,
                    token=token,
                    normalized=normalized,
                    category="desconocido",
                    status="desconocido",
                )
            ],
        )

    def _article_for_subject(self, subject: str, rng: random.Random) -> str:
        number, gender = _subject_profile(subject)
        candidates: list[str] = []
        for article in self.lexicon.articles:
            article_number, article_gender = _article_profile(article)
            if article_number is None:
                continue
            if number is not None and article_number != number:
                continue
            if gender is not None and article_gender is not None and article_gender != gender:
                continue
            candidates.append(article)

        if candidates:
            if gender is None:
                preferred = ["el", "un"] if number == "sg" else ["los", "unos"]
                for preferred_article in preferred:
                    for candidate in candidates:
                        if normalize_lookup(candidate) == preferred_article:
                            return candidate
            return rng.choice(candidates)
        return rng.choice(self.lexicon.articles)

    def _pick_coherent_verb_and_complement(
        self,
        subject: str,
        rng: random.Random,
    ) -> tuple[str, str]:
        subject_norm = normalize_lookup(subject)
        coherent_pairs: list[tuple[str, str]] = []

        for verb in self.lexicon.verbs:
            for complement in self.lexicon.complements:
                complement_norm = normalize_lookup(complement)
                if complement_norm == subject_norm:
                    continue
                pair = (verb, complement)
                if not self._violates_semantic_rule(verb, complement):
                    coherent_pairs.append(pair)

        if not coherent_pairs:
            raise ValueError(
                "No hay verbos y complementos coherentes suficientes para construir una frase coherente."
            )

        return rng.choice(coherent_pairs)

    def _violates_semantic_rule(self, verb: str, complement: str) -> bool:
        return _semantic_rule_key(verb, complement) in self.lexicon.reglas_semanticas

    def _validate_coherence(
        self,
        raw_input: str,
        tokens: list[str],
        mode: str,
        ordered_tokens: list[str],
        trace: list[WordTraceStep],
    ) -> WordGrammarResult | None:
        article, subject = ordered_tokens[0], ordered_tokens[1]
        article_number, article_gender = _article_profile(article)
        subject_number, subject_gender = _subject_profile(subject)

        if article_number is not None and subject_number is not None and article_number != subject_number:
            return self._coherence_failure(
                raw_input,
                tokens,
                mode,
                ordered_tokens,
                trace,
                article,
                "articles",
                f"Error de numero: el articulo {article!r} está en plural y {subject!r} en singular. Deben coincidir."
            )

        if article_gender is not None and subject_gender is not None and article_gender != subject_gender:
            return self._coherence_failure(
                raw_input,
                tokens,
                mode,
                ordered_tokens,
                trace,
                article,
                "articles",
                f"Error de genero: el articulo {article!r} no coincide con el sujeto {subject!r}."
            )

        # Validación adicional: complemento no igual al sujeto
        complement = ordered_tokens[3]
        if normalize_lookup(complement) == normalize_lookup(subject):
            return self._coherence_failure(
                raw_input,
                tokens,
                mode,
                ordered_tokens,
                trace,
                complement,
                "complements",
                f"Error de coherencia: el complemento {complement!r} no puede ser igual al sujeto {subject!r}."
            )

        # Validación semántica básica: reglas desde archivo TXT
        verbo = ordered_tokens[2]
        if self._violates_semantic_rule(verbo, complement):
            return self._coherence_failure(
                raw_input,
                tokens,
                mode,
                ordered_tokens,
                trace,
                complement,
                "complements",
                f"Error de coherencia: el complemento {complement!r} no es compatible con el verbo {verbo!r}."
            )

        trace.append(
            WordTraceStep(
                index=len(trace) + 1,
                token=complement,
                normalized=normalize_lookup(complement),
                category="complements",
                status="coherente",
            )
        )
        return None

    def _coherence_failure(
        self,
        raw_input: str,
        tokens: list[str],
        mode: str,
        ordered_tokens: list[str],
        trace: list[WordTraceStep],
        focus_token: str,
        focus_category: str,
        error: str,
    ) -> WordGrammarResult:
        coherence_step = WordTraceStep(
            index=len(trace) + 1,
            token=focus_token,
            normalized=normalize_lookup(focus_token),
            category=focus_category,
            status="incoherente",
        )
        return WordGrammarResult(
            raw_input=raw_input,
            tokens=tuple(tokens),
            mode=mode,
            accepted=False,
            ordered_sentence=sentence_case(ordered_tokens),
            error=error,
            trace=trace + [coherence_step],
        )
