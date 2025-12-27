from dataclasses import dataclass
from typing import Literal

OperandKind = Literal["reg", "immediate", "indexed", "indirect", "autoinc", "symbolic", "absolute"]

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

Statement = Label | Definition | Instruction
Program = list[Statement]
