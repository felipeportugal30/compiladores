import argparse
from pathlib import Path

from .compiler import compile_source


def main() -> int:
    parser = argparse.ArgumentParser(description="Análise semântica e geração de TAC para um subconjunto de Java")
    parser.add_argument("arquivo", type=Path, help="arquivo-fonte .java")
    parser.add_argument("--buffer-size", type=int, default=64, help="tamanho dos buffers do lexer")
    parser.add_argument("--quadruplas", action="store_true", help="exibe também as quádruplas")
    args = parser.parse_args()

    if args.arquivo.suffix.lower() != ".java":
        parser.error("o arquivo de entrada deve possuir a extensão .java")

    try:
        result = compile_source(args.arquivo.read_text(encoding="utf-8"), args.buffer_size)
    except (OSError, UnicodeError, ValueError) as error:
        parser.error(str(error))

    if result.stage == "semântica":
        print("TABELA DE SÍMBOLOS")
        print(f"{'lexema':<20} {'type':<8} {'width (bytes)':>13} {'offset':>8}")
        for symbol in result.symbols:
            print(f"{symbol.lexeme:<20} {symbol.type:<8} {symbol.width:>13} {symbol.offset:>8}")
        print()

    if not result.accepted:
        print(f"VEREDITO: programa rejeitado na análise {result.stage}.")
        for error in result.errors:
            print(f"- {error}")
        return 1

    print("VEREDITO: programa aceito na análise semântica.")
    print("\nCÓDIGO DE TRÊS ENDEREÇOS")
    for instruction in result.quadruples:
        print(instruction.to_tac())
    if args.quadruplas:
        print("\nQUÁDRUPLAS")
        print(f"{'op':<10} {'arg1':<20} {'arg2':<20} resultado")
        for quad in result.quadruples:
            print(f"{quad.op:<10} {quad.arg1:<20} {quad.arg2:<20} {quad.result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
