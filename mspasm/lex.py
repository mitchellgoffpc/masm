import re
from pathlib import Path

from mspasm.types import Definition, Instruction, Label, Operand, Program

REGISTER_RE = re.compile(r"r(\d+)$", re.IGNORECASE)
INDEXED_RE = re.compile(r"(.+)\((r\d+)\)$", re.IGNORECASE)

def strip_comment(line: str) -> str:
    if ";" in line:
        line, *_ = line.split(";", 1)
    return line.strip()

def parse_number(token: str) -> int:
    token = token.strip()
    if token.startswith(("0x", "0X", "-0x", "-0X")):
        return int(token, 16)
    if token.startswith(("0b", "0B", "-0b", "-0B")):
        return int(token, 2)
    if token.startswith(("0o", "0O", "-0o", "-0O")):
        return int(token, 8)
    return int(token, 10)

def parse_register(token: str) -> int:
    match = REGISTER_RE.match(token)
    if not match:
        raise ValueError(f"Invalid register '{token}'")
    reg = int(match.group(1))
    if not 0 <= reg <= 15:
        raise ValueError(f"Register out of range: {token}")
    return reg


# Operand parsing

def parse_operand(token: str, line: int) -> Operand:
    tok = token.strip()
    if not tok:
        raise ValueError(f"Empty operand on line {line}")

    if tok.startswith("#"):
        inner = tok[1:]
        try:
            return Operand(kind="immediate", value=parse_number(inner))
        except ValueError:
            return Operand(kind="immediate", label=inner)

    if tok.startswith("&"):
        inner = tok[1:]
        try:
            return Operand(kind="absolute", value=parse_number(inner))
        except ValueError:
            return Operand(kind="absolute", label=inner)

    if tok.startswith("@"):
        reg_token = tok[1:]
        autoinc = reg_token.endswith("+")
        if autoinc:
            reg_token = reg_token[:-1]
        return Operand(kind="autoinc" if autoinc else "indirect", reg=parse_register(reg_token))

    indexed = INDEXED_RE.match(tok)
    if indexed:
        offset_token, reg_token = indexed.groups()
        try:
            return Operand(kind="indexed", reg=parse_register(reg_token), offset=parse_number(offset_token.strip()))
        except ValueError:
            raise ValueError(f"Invalid indexed offset '{offset_token}' on line {line}")

    if REGISTER_RE.match(tok):
        return Operand(kind="reg", reg=parse_register(tok))

    return Operand(kind="symbolic", label=tok)


# Line parsing

def parse_line(line: str, line_no: int) -> Program:
    clean = strip_comment(line)
    if not clean:
        return []

    parts = clean.split()
    label_token = None

    if parts[0].endswith(":"):
        label_token = parts[0][:-1]
        parts = parts[1:]
        if not parts:
            return [Label(name=label_token, line=line_no)]

    if len(parts) >= 2 and parts[1].lower() == "equ":
        name = parts[0] if not label_token else label_token
        value_token = " ".join(parts[2:])
        if not name:
            raise ValueError(f"'equ' requires a label on line {line_no}")
        if not value_token:
            raise ValueError(f"Missing value for 'equ' on line {line_no}")
        try:
            return [Definition(name=name, value=parse_number(value_token.strip()), line=line_no)]
        except ValueError as exc:
            raise ValueError(f"Invalid 'equ' value '{value_token}' on line {line_no}") from exc

    if parts and parts[0].lower() == "equ":
        name = label_token
        value_token = " ".join(parts[1:])
        if not name:
            raise ValueError(f"'equ' requires a label on line {line_no}")
        if not value_token:
            raise ValueError(f"Missing value for 'equ' on line {line_no}")
        try:
            return [Definition(name=name, value=parse_number(value_token.strip()), line=line_no)]
        except ValueError as exc:
            raise ValueError(f"Invalid 'equ' value '{value_token}' on line {line_no}") from exc

    mnemonic = parts[0]
    operand_str = " ".join(parts[1:])
    operands: list[Operand] = []

    if operand_str:
        raw_operands = [op for op in operand_str.split(",") if op.strip()]
        operands = [parse_operand(op, line_no) for op in raw_operands]

    byte_mode = False
    if mnemonic.lower().endswith(".b"):
        mnemonic = mnemonic[:-2]
        byte_mode = True
    elif mnemonic.lower().endswith(".w"):
        mnemonic = mnemonic[:-2]

    instr = Instruction(mnemonic=mnemonic.lower(), operands=operands, byte_mode=byte_mode, line=line_no)
    statements: Program = []
    if label_token:
        statements.append(Label(name=label_token, line=line_no))
    statements.append(instr)
    return statements


def parse_source(source: str) -> Program:
    statements: Program = []
    for idx, line in enumerate(source.splitlines(), start=1):
        statements.extend(parse_line(line, idx))
    return statements
