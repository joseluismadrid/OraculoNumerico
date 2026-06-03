import random
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from oraculo_numerico import OraculoNumerico
from word_grammar import LexiconStore, WordGrammarEngine


def write_lexicons(
    base: Path,
    *,
    articles: tuple[str, ...],
    subjects: tuple[str, ...],
    verbs: tuple[str, ...],
    modifiers: tuple[str, ...],
    complements: tuple[str, ...] = ("pescado", "manzana", "carta", "historia", "plan", "tesoro"),
    rules: tuple[tuple[str, str], ...] = (),
) -> None:
    base.mkdir(parents=True, exist_ok=True)
    (base / "articulos.txt").write_text("\n".join(articles) + "\n", encoding="utf-8")
    (base / "sujetos.txt").write_text("\n".join(subjects) + "\n", encoding="utf-8")
    (base / "verbos.txt").write_text("\n".join(verbs) + "\n", encoding="utf-8")
    (base / "complementos.txt").write_text("\n".join(complements) + "\n", encoding="utf-8")
    (base / "modificadores.txt").write_text("\n".join(modifiers) + "\n", encoding="utf-8")
    if rules:
        (base / "reglas_semanticas.txt").write_text(
            "\n".join(f"{verb}:{complement}" for verb, complement in rules) + "\n",
            encoding="utf-8",
        )


class OraculoNumericoTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TemporaryDirectory()
        self.base = Path(self.tmp.name)
        write_lexicons(
            self.base,
            articles=("El", "La", "Un", "Una"),
            subjects=("sol", "luna", "perro", "gato"),
            verbs=("duerme", "salta", "come", "canta", "corre", "bebe"),
            modifiers=("silencioso", "brillante", "ruidosamente", "felizmente"),
        )
        self.machine = OraculoNumerico(LexiconStore(self.base))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_valid_phrase(self) -> None:
        result = self.machine.run("14459")
        self.assertTrue(result.accepted)
        self.assertEqual(result.output, "La luna corre tesoro felizmente")
        self.assertEqual(result.final_state, "qA")

    def test_invalid_start_symbol(self) -> None:
        result = self.machine.run("94459")
        self.assertFalse(result.accepted)
        self.assertEqual(result.output, "XXX")
        self.assertIn("articulo", result.error.lower())

    def test_incomplete_input(self) -> None:
        result = self.machine.run("1445")
        self.assertFalse(result.accepted)
        self.assertEqual(result.output, "La luna corre tesoro XXX")
        self.assertIn("modificador final", result.error.lower())

    def test_extra_digits(self) -> None:
        result = self.machine.run("144590")
        self.assertFalse(result.accepted)
        self.assertEqual(result.output, "La luna corre tesoro felizmente XXX")
        self.assertIn("frase ya estaba completa", result.error.lower())

    def test_randomized_vocabulary_still_builds_valid_sentence(self) -> None:
        rng = random.Random(7)
        self.machine.randomize_vocabulary(rng)
        digits = self.machine.generate_random_input(rng)
        result = self.machine.run(digits)
        self.assertTrue(result.accepted)
        self.assertEqual(len(digits), 5)
        self.assertEqual(len(result.output.split()), 5)

    def test_custom_vocabulary_is_used(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            write_lexicons(
                base,
                articles=("Mi", "Tu", "Su"),
                subjects=("casa", "gato", "barco", "nube"),
                verbs=("salta", "mira", "corre", "duerme", "canta", "brilla"),
                complements=("cielo", "mar", "ruta", "brisa", "color", "musica"),
                modifiers=("suavemente", "rapido", "tranquilo", "alegremente"),
            )
            machine = OraculoNumerico(LexiconStore(base))
            result = machine.run("14459")
            self.assertTrue(result.accepted)
            self.assertEqual(result.output, "Tu gato canta musica alegremente")

    def test_custom_vocabulary_keeps_case_accents_and_symbols(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            write_lexicons(
                base,
                articles=("Él", "La", "Un"),
                subjects=("niña", "corazón", "árbol", "avión"),
                verbs=("canta", "mira", "corre", "duerme", "brilla", "vuela"),
                complements=("música", "viento", "cielo", "jardín", "sueño", "¡color!"),
                modifiers=("rápidamente", "suavemente", "con-fuerza", "¡felizmente!"),
            )
            machine = OraculoNumerico(LexiconStore(base))
            result = machine.run("14459")
            self.assertTrue(result.accepted)
            self.assertEqual(result.output, "La corazón brilla ¡color! ¡felizmente!")

    def test_numeric_mode_warns_when_lexicon_is_incomplete(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            write_lexicons(
                base,
                articles=("El", "La"),
                subjects=("sol", "luna", "perro", "gato"),
                verbs=("duerme", "salta", "come", "canta", "corre", "bebe"),
                modifiers=("silencioso", "brillante", "ruidosamente", "felizmente"),
            )
            machine = OraculoNumerico(LexiconStore(base))
            result = machine.run("14459")
            self.assertFalse(result.accepted)
            self.assertIn("articulos.txt", result.error.lower())

    def test_graph_keeps_five_processing_states(self) -> None:
        edges = self.machine.graph_edges()
        self.assertEqual(len(edges), 5)
        self.assertEqual(edges[0].source, "q0")
        self.assertEqual(edges[-1].target, "qA")
        self.assertIn("5 estados de procesamiento", self.machine.graph_overview())
        self.assertIn('q4 -> qA [label="6-9 / modificador"]', self.machine.graph_dot())

    def test_word_mode_organizes_sentence_from_txt_lexicon(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            write_lexicons(
                base,
                articles=("el", "la", "un"),
                subjects=("juan", "maria", "perro", "gato"),
                verbs=("duerme", "salta", "corre", "come", "canta", "bebe"),
                modifiers=("silencioso", "brillante", "rapidamente", "felizmente"),
            )

            engine = WordGrammarEngine(LexiconStore(base))
            result = engine.analyze("juan el duerme pescado silencioso", mode="organizar")
            self.assertTrue(result.accepted)
            self.assertEqual(result.ordered_sentence, "El juan duerme pescado silencioso")

    def test_word_mode_strict_rejects_reordered_sentence(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            write_lexicons(
                base,
                articles=("el", "la", "un"),
                subjects=("juan", "maria", "perro", "gato"),
                verbs=("duerme", "salta", "corre", "come", "canta", "bebe"),
                modifiers=("silencioso", "brillante", "rapidamente", "felizmente"),
            )

            engine = WordGrammarEngine(LexiconStore(base))
            result = engine.analyze("juan el duerme pescado silencioso", mode="estricto")
            self.assertFalse(result.accepted)
            self.assertIn("articulo", result.error.lower())

    def test_word_mode_accepts_case_and_punctuation(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            write_lexicons(
                base,
                articles=("el", "la", "un"),
                subjects=("juan", "maria", "perro", "gato"),
                verbs=("duerme", "salta", "corre", "come", "canta", "bebe"),
                modifiers=("silencioso", "brillante", "rapidamente", "felizmente"),
            )

            engine = WordGrammarEngine(LexiconStore(base))
            result = engine.analyze("JUAN, el duerme pescado silencioso.", mode="organizar")
            self.assertTrue(result.accepted)
            self.assertEqual(result.ordered_sentence, "El JUAN duerme pescado silencioso")

    def test_word_mode_accepts_accents(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            write_lexicons(
                base,
                articles=("el", "la", "un"),
                subjects=("maría", "juan", "perro", "gato"),
                verbs=("ríe", "salta", "corre", "come", "canta", "bebe"),
                modifiers=("rápidamente", "silencioso", "felizmente", "brillante"),
            )

            engine = WordGrammarEngine(LexiconStore(base))
            result = engine.analyze("MARÍA, la ríe historia rápidamente!", mode="organizar")
            self.assertTrue(result.accepted)
            self.assertEqual(result.ordered_sentence, "La MARÍA ríe historia rápidamente")

    def test_word_mode_warns_when_lexicon_is_empty(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            engine = WordGrammarEngine(LexiconStore(base))
            result = engine.analyze("juan el duerme pescado silencioso", mode="organizar")
            self.assertFalse(result.accepted)
            self.assertIn("debe ingresar un vocabulario", result.error.lower())

    def test_word_mode_can_build_a_real_example_from_txt(self) -> None:
        engine = WordGrammarEngine(LexiconStore(self.base))
        sentence = engine.sample_sentence(random.Random(11))
        result = engine.analyze(sentence, mode="estricto")
        self.assertTrue(result.accepted)
        self.assertEqual(len(sentence.split()), 5)

    def test_word_mode_sample_sentence_avoids_semantic_conflicts(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            write_lexicons(
                base,
                articles=("el", "la", "un"),
                subjects=("gato", "maria", "perro", "juan"),
                verbs=("come",),
                complements=("poema", "pescado"),
                modifiers=("rapido", "silencioso", "felizmente", "debil"),
                rules=(("come", "poema"),),
            )

            engine = WordGrammarEngine(LexiconStore(base))
            sentence = engine.sample_sentence(random.Random(5))
            self.assertNotIn("poema", sentence.lower())
            result = engine.analyze(sentence, mode="estricto")
            self.assertTrue(result.accepted)

    def test_word_mode_accepts_agreement(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            write_lexicons(
                base,
                articles=("el", "la", "los", "las"),
                subjects=("gato", "gata", "juan", "maria"),
                verbs=("come", "duerme", "corre", "salta", "canta", "mira"),
                modifiers=("rapido", "debil", "silencioso", "felizmente"),
            )

            engine = WordGrammarEngine(LexiconStore(base))
            result = engine.analyze("EL GATO COME PESCADO RAPIDO", mode="organizar")
            self.assertTrue(result.accepted)
            self.assertEqual(result.ordered_sentence, "EL GATO COME PESCADO RAPIDO")

    def test_word_mode_rejects_article_subject_disagreement(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            write_lexicons(
                base,
                articles=("el", "la", "los", "las"),
                subjects=("gato", "gata", "juan", "maria"),
                verbs=("come", "duerme", "corre", "salta", "canta", "mira"),
                modifiers=("rapido", "debil", "silencioso", "felizmente"),
            )

            engine = WordGrammarEngine(LexiconStore(base))
            result = engine.analyze("LOS JUAN COME PESCADO DEBIL", mode="organizar")
            self.assertFalse(result.accepted)
            self.assertIn("numero", result.error.lower())

    def test_word_mode_rejects_incoherent_complement(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            write_lexicons(
                base,
                articles=("el", "la", "los", "las"),
                subjects=("gato", "gata", "juan", "maria"),
                verbs=("come", "duerme", "corre", "salta", "canta", "mira"),
                complements=("poema", "cuento", "historia", "pescado"),
                modifiers=("rapido", "debil", "silencioso", "felizmente"),
                rules=(("come", "poema"), ("corre", "cuento")),
            )

            engine = WordGrammarEngine(LexiconStore(base))
            result = engine.analyze("EL GATO COME POEMA RAPIDO", mode="organizar")
            self.assertFalse(result.accepted)
            self.assertIn("complemento", result.error.lower())


if __name__ == "__main__":
    unittest.main()
