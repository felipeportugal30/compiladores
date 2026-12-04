from __future__ import annotations

from dataclasses import dataclass

from analisador_sintatico.grammar import EPSILON
from analisador_sintatico.parser import ParseNode, ParserToken

from .tac import Quadruple


WIDTHS = {"int": 4, "float": 8, "char": 1}
RELATIONAL = {"==", "!=", "<", ">"}


@dataclass(frozen=True)
class Symbol:
    lexeme: str
    type: str
    width: int
    offset: int
    address: str


@dataclass(frozen=True)
class Value:
    type: str
    place: str


def token_of(node: ParseNode) -> ParserToken:
    assert node.token is not None
    return node.token


class SemanticAnalyzer:
    def __init__(self, identifiers: set[str]) -> None:
        self.symbols: list[Symbol] = []
        self.errors: list[str] = []
        self.code: list[Quadruple] = []
        self.scopes: list[dict[str, Symbol]] = []
        self.offset = 0
        self.temporary_count = 0
        self.label_count = 0
        self.identifiers = identifiers
        self.declared_names: set[str] = set()

    def analyze(self, tree: ParseNode) -> None:
        self._block(tree.children[11])

    def _block(self, commands: ParseNode) -> None:
        self.scopes.append({})
        while commands.children[0].symbol != EPSILON:
            command, commands = commands.children
            statement = command.children[0]
            if statement.symbol == "DECL":
                self._declare(statement)
            elif statement.symbol == "ATRIB":
                self._assign(statement)
            else:
                self._control(statement)
        self.scopes.pop()

    def _lookup(self, name: str) -> Symbol | None:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def _error(self, token: ParserToken, message: str) -> None:
        self.errors.append(f"{message} (linha {token.line}, coluna {token.column}).")

    def _resolve(self, token: ParserToken) -> Symbol | None:
        symbol = self._lookup(token.lexeme)
        if symbol is None:
            self._error(token, f"Variável {token.lexeme!r} não declarada")
        return symbol

    def _declare(self, node: ParseNode) -> None:
        type_node, identifier, _ = node.children
        token = token_of(identifier)
        name = token.lexeme
        if self._lookup(name) is not None:
            self._error(token, f"Redeclaração da variável {name!r}")
            return

        type_name = type_node.children[0].symbol
        address = f"{name}@{self.offset}" if name in self.declared_names else name
        symbol = Symbol(name, type_name, WIDTHS[type_name], self.offset, address)
        self.declared_names.add(name)
        self.scopes[-1][name] = symbol
        self.symbols.append(symbol)
        self.offset += symbol.width

    def _assign(self, node: ParseNode) -> None:
        identifier, operator, expression, _ = node.children
        target = self._resolve(token_of(identifier))
        value = self._expression(expression)
        if target is None or value is None:
            return

        if target.type == "float" and value.type == "int":
            value = self._widen(value)
        elif target.type != value.type:
            problem = "Estreitamento inválido" if target.type == "int" and value.type == "float" else "Atribuição incompatível"
            self._error(token_of(operator), f"{problem} para {target.lexeme!r}: {target.type} recebendo {value.type}")
            return
        self.code.append(Quadruple("=", value.place, result=target.address))

    def _control(self, node: ParseNode) -> None:
        is_loop = node.symbol == "WHILE_STMT"
        start = ""
        if is_loop:
            start = self._new_label()
            self.code.append(Quadruple("label", result=start))

        left, operator, right = node.children[2].children
        condition = self._binary(
            token_of(operator.children[0]), self._expression(left), self._expression(right)
        )
        exit_label = self._new_label()
        if condition is not None:
            self.code.append(Quadruple("ifFalse", condition.place, result=exit_label))
        self._block(node.children[5])

        if is_loop:
            self.code.append(Quadruple("goto", result=start))
        else:
            alternative = node.children[7]
            if alternative.children[0].symbol != EPSILON:
                end = self._new_label()
                self.code.append(Quadruple("goto", result=end))
                self.code.append(Quadruple("label", result=exit_label))
                self._block(alternative.children[2])
                exit_label = end
        self.code.append(Quadruple("label", result=exit_label))

    def _expression(self, node: ParseNode) -> Value | None:
        if node.symbol == "F":
            first = node.children[0]
            if first.symbol == "(":
                return self._expression(node.children[1])
            token = token_of(first)
            if first.symbol == "id":
                symbol = self._resolve(token)
                return Value(symbol.type, symbol.address) if symbol is not None else None
            if first.symbol == "char_lit":
                return Value("char", token.lexeme)
            return Value("float" if "." in token.lexeme else "int", token.lexeme)

        operand, tail = node.children
        value = self._expression(operand)
        # As caudas LL(1) são recursivas à direita. O acumulador preserva a associatividade à esquerda.
        while tail.children[0].symbol != EPSILON:
            operator, operand, tail = tail.children
            value = self._binary(token_of(operator), value, self._expression(operand))
        return value

    def _binary(self, operator: ParserToken, left: Value | None, right: Value | None) -> Value | None:
        if left is None or right is None:
            return None
        if "char" in (left.type, right.type):
            self._error(operator, f"Operador {operator.lexeme!r} aceita apenas int e float")
            return None

        if left.type != right.type:
            left = self._widen(left)
            right = self._widen(right)
        result_type = "bool" if operator.lexeme in RELATIONAL else left.type
        return self._temporary(result_type, operator.lexeme, left.place, right.place)

    def _widen(self, value: Value) -> Value:
        if value.type == "int":
            return self._temporary("float", "float", value.place)
        return value

    def _temporary(self, type_name: str, op: str, arg1: str, arg2: str = "") -> Value:
        while True:
            self.temporary_count += 1
            name = f"t{self.temporary_count}"
            if name not in self.identifiers:
                break
        self.code.append(Quadruple(op, arg1, arg2, name))
        return Value(type_name, name)

    def _new_label(self) -> str:
        self.label_count += 1
        return f"L{self.label_count}"
