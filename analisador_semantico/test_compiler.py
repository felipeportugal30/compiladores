import unittest
from pathlib import Path

from analisador_semantico.compiler import compile_source


EXAMPLES = Path(__file__).parent / "examples"


def compile_body(body):
    return compile_source(f"public class Teste {{ public static void main() {{ {body} }} }}")


class CompilerTests(unittest.TestCase):
    def test_required_success_example(self):
        result = compile_source((EXAMPLES / "Exemplo1_SucessoTAC.java").read_text(encoding="utf-8"))
        self.assertTrue(result.accepted)
        self.assertEqual(
            [(s.lexeme, s.type, s.width, s.offset) for s in result.symbols],
            [("a", "int", 4, 0), ("b", "int", 4, 4), ("resultado", "float", 8, 8)],
        )
        self.assertEqual([q.to_tac() for q in result.quadruples], """a = 10
t1 = a + 5
t2 = t1 * 2
b = t2
t3 = b > 20
if False t3 goto L1
t4 = float(b)
t5 = t4 / 2.5
resultado = t5
goto L2
L1:
t6 = a - 1
t7 = float(t6)
resultado = t7
L2:""".splitlines())

    def test_required_error_examples(self):
        cases = {
            "Exemplo2_ErroEscopo.java": ("Redeclaração", "'b' não declarada"),
            "Exemplo3_ErroTipos.java": ("Estreitamento inválido", "Atribuição incompatível"),
        }
        for filename, messages in cases.items():
            with self.subTest(filename=filename):
                result = compile_source((EXAMPLES / filename).read_text(encoding="utf-8"))
                self.assertFalse(result.accepted)
                self.assertEqual(result.stage, "semântica")
                self.assertEqual(result.quadruples, ())
                self.assertEqual(len(result.errors), len(messages))
                for message, error in zip(messages, result.errors):
                    self.assertIn(message, error)

    def test_character_assignment_and_invalid_operators(self):
        result = compile_body(r"char a; char b; a = '\n'; b = (a);")
        self.assertTrue(result.accepted)
        self.assertEqual([s.offset for s in result.symbols], [0, 1])
        self.assertEqual([q.to_tac() for q in result.quadruples], [r"a = '\n'", "b = a"])

        result = compile_body("char a; a = 'x' + 1; if (a == 'z') {}")
        self.assertEqual(len(result.errors), 2)
        self.assertEqual(result.quadruples, ())

    def test_loop_associativity_and_temporary_collision(self):
        result = compile_body("int t1; t1 = 12 / 2 / 3; while (t1 < 2.5) { t1 = t1 + 1; }")
        self.assertTrue(result.accepted)
        self.assertEqual([q.to_tac() for q in result.quadruples], """t2 = 12 / 2
t3 = t2 / 3
t1 = t3
L1:
t4 = float(t1)
t5 = t4 < 2.5
if False t5 goto L2
t6 = t1 + 1
t1 = t6
goto L1
L2:""".splitlines())

    def test_block_scope_and_distinct_addresses(self):
        result = compile_body("if (0 < 1) { int a; a = 2; } else { char a; a = 'x'; }")
        self.assertTrue(result.accepted)
        self.assertEqual([s.address for s in result.symbols], ["a", "a@4"])

        result = compile_body("if (0 < 1) { int a; } a = 1;")
        self.assertIn("'a' não declarada", result.errors[0])

    def test_frontend_errors_block_semantic_analysis(self):
        for body, stage in [("int a; a = @;", "sintática"), ("int a; a = #;", "léxica")]:
            with self.subTest(stage=stage):
                result = compile_body(body)
                self.assertFalse(result.accepted)
                self.assertEqual(result.stage, stage)
                self.assertEqual(result.symbols, ())
                self.assertEqual(result.quadruples, ())
