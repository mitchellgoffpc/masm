from dataclasses import dataclass
from typing import Literal

OperandKind = Literal["reg", "immediate", "indexed", "indirect", "autoinc", "symbolic", "absolute"]
DirectiveKind = Literal["include", "org", "dw"]

@dataclass
class Operand:
    kind: OperandKind
    reg: int | None = None
    value: int | None = None
    label: str | None = None
    offset: int | None = None

@dataclass
class Instruction:
    mnemonic: str
    operands: list[Operand]
    byte_mode: bool
    line: int

@dataclass
class Label:
    name: str
    line: int

@dataclass
class Definition:
    name: str
    value: int
    line: int

@dataclass
class Directive:
    kind: DirectiveKind
    value: str | int | None
    line: int

Statement = Label | Definition | Instruction | Directive
Program = list[Statement]
