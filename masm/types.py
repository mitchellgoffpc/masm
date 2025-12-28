from __future__ import annotations
from dataclasses import dataclass
from typing import Literal

@dataclass
class Operation:
    left: Expression
    op: str
    right: Expression

@dataclass
class RegisterOperand:
    reg: int
    autoinc: bool = False
    offset: int | None = None
    indirect: bool = False

@dataclass
class ConstantOperand:
    value: Expression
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
    value: Expression
    line: int

@dataclass
class Directive:
    kind: Literal["include", "org", "dw"]
    value: Expression
    line: int

Expression = int | str | Operation
Operand = RegisterOperand | ConstantOperand
Statement = Label | Definition | Instruction | Directive
Program = list[Statement]
