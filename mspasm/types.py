from __future__ import annotations
from dataclasses import dataclass
from typing import Literal

@dataclass
class RegisterOperand:
    reg: int
    autoinc: bool = False
    offset: int | None = None
    indirect: bool = False

@dataclass
class ConstantOperand:
    value: str | int
    kind: Literal['immediate', 'absolute', 'relative'] = 'immediate'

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
    value: str | int
    line: int

@dataclass
class Directive:
    kind: Literal["include", "org", "dw"]
    value: str | int
    line: int

Operand = RegisterOperand | ConstantOperand
Statement = Label | Definition | Instruction | Directive
Program = list[Statement]
