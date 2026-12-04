from dataclasses import dataclass

from analisador_lexico.lexer import analyze
from analisador_sintatico.grammar import GRAMMAR
from analisador_sintatico.parser import PredictiveParser

from .semantic import SemanticAnalyzer, Symbol
from .tac import Quadruple


COMPILER_GRAMMAR = {
    **GRAMMAR,
    "CMD": (*GRAMMAR["CMD"], ("WHILE_STMT",)),
    "F": (*GRAMMAR["F"], ("char_lit",)),
    "WHILE_STMT": (("while", "(", "COND", ")", "{", "CMDS", "}"),),
}


@dataclass(frozen=True)
class CompilationResult:
    stage: str
    errors: tuple[str, ...] = ()
    symbols: tuple[Symbol, ...] = ()
    quadruples: tuple[Quadruple, ...] = ()

    @property
    def accepted(self) -> bool:
        return not self.errors


def compile_source(source: str, buffer_size: int = 64) -> CompilationResult:
    tokens, identifiers = analyze(source, buffer_size)
    lexical_errors = tuple(
        f"{token.attribute}: {token.lexeme!r} (linha {token.line}, coluna {token.column})."
        for token in tokens
        if token.type == "ERROR"
    )
    if lexical_errors:
        return CompilationResult("léxica", lexical_errors)

    parsed = PredictiveParser(grammar=COMPILER_GRAMMAR).parse(tokens, collect_trace=False)
    if not parsed.accepted:
        return CompilationResult("sintática", tuple(error.message for error in parsed.errors))

    semantic = SemanticAnalyzer(set(identifiers))
    semantic.analyze(parsed.tree)
    return CompilationResult(
        "semântica",
        tuple(semantic.errors),
        tuple(semantic.symbols),
        () if semantic.errors else tuple(semantic.code),
    )
