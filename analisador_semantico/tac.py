from dataclasses import dataclass


@dataclass(frozen=True)
class Quadruple:
    op: str
    arg1: str = ""
    arg2: str = ""
    result: str = ""

    def to_tac(self) -> str:
        if self.op == "label":
            return f"{self.result}:"
        if self.op == "goto":
            return f"goto {self.result}"
        if self.op == "ifFalse":
            return f"if False {self.arg1} goto {self.result}"
        if self.op == "=":
            return f"{self.result} = {self.arg1}"
        if self.op == "float":
            return f"{self.result} = float({self.arg1})"
        return f"{self.result} = {self.arg1} {self.op} {self.arg2}"
