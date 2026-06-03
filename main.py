from __future__ import annotations

import argparse
import sys

from oraculo_numerico import OraculoNumerico
from word_grammar import CATEGORY_LABELS, LexiconStore, WordGrammarEngine


def print_trace(trace) -> None:
    if not trace:
        print("Traza: sin pasos ejecutados")
        return

    print("Traza")
    print(f"{'Paso':<5} {'Estado':<7} {'Lee':<5} {'Escribe':<13} {'Siguiente':<10}")
    print("-" * 46)
    for step in trace:
        print(
            f"{step.index:<5} {step.state:<7} {step.symbol:<5} "
            f"{step.write:<13} {step.next_state:<10}"
        )


def print_word_trace(trace) -> None:
    if not trace:
        print("Traza: sin pasos ejecutados")
        return

    print("Traza")
    print(f"{'Paso':<5} {'Palabra':<18} {'Normalizada':<18} {'Categoria':<13} {'Estado':<12}")
    print("-" * 72)
    for step in trace:
        category = CATEGORY_LABELS.get(step.category, step.category)
        print(
            f"{step.index:<5} {step.token:<18} {step.normalized:<18} "
            f"{category:<13} {step.status:<12}"
        )


def print_graph(machine: OraculoNumerico) -> None:
    print("Grafo de estados")
    print(machine.graph_overview())
    print("")
    print(f"{'Origen':<8} {'Destino':<8} {'Etiqueta':<24}")
    print("-" * 44)
    for edge in machine.graph_edges():
        print(f"{edge.source:<8} {edge.target:<8} {edge.label:<24}")
    print("")
    print("DOT")
    print(machine.graph_dot())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Mini proyecto del Oraculo Numerico y la validacion por palabras."
    )
    parser.add_argument(
        "entrada",
        nargs="?",
        help="Secuencia de 5 digitos, por ejemplo 14459.",
    )
    parser.add_argument(
        "--sin-traza",
        action="store_true",
        help="No mostrar la tabla de pasos.",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Abrir la interfaz grafica en lugar de usar la consola.",
    )
    parser.add_argument(
        "--texto",
        help="Frase de 5 palabras: articulo, sujeto, verbo, complemento y modificador.",
    )
    parser.add_argument(
        "--modo-palabras",
        choices=("estricto", "organizar"),
        default="organizar",
        help="Modo para analizar frases por palabras.",
    )
    parser.add_argument(
        "--lexicons",
        help="Ruta de la carpeta con los archivos TXT de vocabulario.",
    )
    parser.add_argument(
        "--grafo",
        action="store_true",
        help="Mostrar el grafo de estados de la maquina numerica.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    lexicon_store = LexiconStore(args.lexicons)
    machine = OraculoNumerico(lexicon_store)

    if args.gui:
        from gui import launch_gui

        launch_gui(
            args.entrada or "",
            args.texto or "",
            args.modo_palabras,
            args.lexicons,
        )
        return 0

    if args.grafo:
        print_graph(machine)
        if args.entrada is None and args.texto is None:
            return 0
        print("")

    if args.texto is not None:
        engine = WordGrammarEngine(lexicon_store)
        result = engine.analyze(args.texto, mode=args.modo_palabras)

        print(f"Entrada: {result.raw_input or '(vacía)'}")
        print(f"Modo: {result.mode}")
        if not args.sin_traza:
            print_word_trace(result.trace)
        print(f"Frase final: {result.ordered_sentence or '-'}")

        if result.accepted:
            print("Resultado: frase valida")
        else:
            print(f"Error: {result.error}")
        return 0

    if args.entrada is None:
        if not sys.stdin.isatty():
            print("Debes pasar la secuencia como argumento.", file=sys.stderr)
            return 2
        entrada = input("Ingresa la secuencia de digitos: ")
    else:
        entrada = args.entrada

    result = machine.run(entrada)

    print(f"Entrada: {result.cleaned_input or '(vacía)'}")
    if not args.sin_traza:
        print_trace(result.trace)
    print(f"Estado final: {result.final_state}")
    print(f"Salida: {result.output}")

    if result.accepted:
        print("Resultado: secuencia valida")
    else:
        print(f"Error: {result.error}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
