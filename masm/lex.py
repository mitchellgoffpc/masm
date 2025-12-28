import re
from pathlib import Path

from masm.types import Definition, Instruction, Label, Operand, Program, Statement, Directive, RegisterOperand, ConstantOperand, Operation, Expression

REGISTER_RE = re.compile(r"r(\d+)$", re.IGNORECASE)
INDEXED_RE = re.compile(r"(.+)\((r\d+)\)$", re.IGNORECASE)

def strip_comment(line: str) -> str:
    if ";" in line:
        line, *_ = line.split(";", 1)
    return line.strip()

def resolve_include_path(name: str, current_file: Path, include_dirs: list[Path]) -> Path:
    path = Path(name)
    if path.is_absolute():
        return path
    if (candidate := current_file.parent / path).exists():
        return candidate
    for include_dir in (*include_dirs, Path.cwd()):
        if (candidate := include_dir / path).exists():
            return candidate
    raise ValueError(f"Include file '{name}' not found")


# Operand parsing

def parse_number(token: str) -> int:
    token = token.strip()
    if token.startswith(("0x", "0X", "-0x", "-0X")):
        value = int(token, 16)
    elif token.startswith(("0b", "0B", "-0b", "-0B")):
        value = int(token, 2)
    elif token.startswith(("0o", "0O", "-0o", "-0O")):
        value = int(token, 8)
    else:
        value = int(token, 10)
    if not (-0x8000 <= value <= 0xFFFF):
        raise ValueError(f"Number out of range: {token}")
    return value

def parse_register(token: str) -> int:
    match = REGISTER_RE.match(token)
    if not match:
        raise ValueError(f"Invalid register '{token}'")
    reg = int(match.group(1))
    if not 0 <= reg <= 15:
        raise ValueError(f"Register out of range: {token}")
    return reg

def parse_expression(token: str) -> Expression:
    token = token.strip()

    for op in ['|', '&', '+', '-', '*', '/', '<<', '>>', '^']:
        if op in token:
            parts = token.rsplit(op, 1)
            if len(parts) == 2:
                left_part, right_part = parts
                if left_part and right_part:
                    return Operation(parse_expression(left_part), op, parse_expression(right_part))

    try:
        return parse_number(token)
    except ValueError:
        return token

def parse_literal_operand(token: str, kind: str) -> ConstantOperand:
    return ConstantOperand(value=parse_expression(token), kind=kind)

def parse_indirect_operand(token: str) -> RegisterOperand:
    autoinc = token.endswith("+")
    return RegisterOperand(reg=parse_register(token[:-1] if autoinc else token), autoinc=autoinc, indirect=True)

def parse_indexed_operand(offset_token: str, reg_token: str, line: int) -> RegisterOperand:
    try:
        return RegisterOperand(reg=parse_register(reg_token), offset=parse_number(offset_token.strip()))
    except ValueError:
        raise ValueError(f"Invalid indexed offset '{offset_token}' on line {line}")

def parse_operand(token: str, line: int) -> Operand:
    tok = token.strip()
    if not tok:
        raise ValueError(f"Empty operand on line {line}")
    elif tok.startswith("#"):
        return parse_literal_operand(tok[1:], kind='immediate')
    elif tok.startswith("&"):
        return parse_literal_operand(tok[1:], kind='absolute')
    elif tok.startswith("@"):
        return parse_indirect_operand(tok[1:])
    elif indexed := INDEXED_RE.match(tok):
        offset_token, reg_token = indexed.groups()
        return parse_indexed_operand(offset_token, reg_token, line)
    elif REGISTER_RE.match(tok):
        return RegisterOperand(reg=parse_register(tok))
    else:
        return ConstantOperand(value=tok, kind='relative')


# Line parsing

def parse_directive(name: str, args: list[str], line_no: int) -> list[Statement]:
    match name.lower():
        case ".include":
            if len(args) != 1:
                raise ValueError(f"'.include' expects exactly 1 argument, got {len(args)} on line {line_no}")
            return [Directive(kind="include", value=args[0].strip("\"'"), line=line_no)]

        case ".org":
            if len(args) != 1:
                raise ValueError(f".org expects exactly 1 argument, got {len(args)} on line {line_no}")
            try:
                value = parse_number(args[0])
            except ValueError as exc:
                raise ValueError(f"Invalid '.org' value '{args[0]}' on line {line_no}") from exc
            if not 0 <= value <= 0xFFFF:
                raise ValueError(f"'.org' value out of range on line {line_no}")
            return [Directive(kind="org", value=value, line=line_no)]

        case ".dw" | "dw":
            if len(args) != 1:
                raise ValueError(f"'.dw' expects exactly 1 argument, got {len(args)} on line {line_no}")
            return [Directive(kind="dw", value=parse_expression(args[0].strip()), line=line_no)]

        case ".msp430" | ".msp430_cpu4":
            return []

        case _:
            raise ValueError(f"Unknown directive '{name}' on line {line_no}")

def parse_definition(parts: list[str], line_no: int) -> Definition:
    if len(parts) != 3:
        raise ValueError(f"Invalid format for 'equ' on line {line_no}")
    return Definition(name=parts[0], value=parse_expression(parts[2].strip()), line=line_no)

def parse_line(line: str, line_no: int) -> list[Statement]:
    statements = []
    parts = strip_comment(line).split()
    if not parts:
        return []

    if parts[0].lower().startswith(".") or parts[0].lower() == "dw":
        return parse_directive(parts[0], parts[1:], line_no)

    if parts[0].endswith(":"):
        statements.append(Label(name=parts[0][:-1], line=line_no))
        parts = parts[1:]
        if not parts:
            return statements

    if len(parts) >= 2 and parts[1].lower() == "equ":
        return [parse_definition(parts, line_no)]

    mnemonic = parts[0].lower()
    operand_str = " ".join(parts[1:])
    operands = [parse_operand(op, line_no) for op in operand_str.split(",") if op.strip()]
    byte_mode = mnemonic.endswith(".b")
    if mnemonic.endswith((".b", ".w")):
        mnemonic = mnemonic[:-2]

    return [*statements, Instruction(mnemonic=mnemonic, operands=operands, byte_mode=byte_mode, line=line_no)]


# File parsing

def parse_file(path: Path, include_dirs: list[Path], seen: set[Path]) -> Program:
    path = path.resolve()
    if path in seen:
        raise ValueError(f"Cyclic include detected for '{path}'")
    seen.add(path)

    source = path.read_text()
    statements: Program = []
    for idx, raw_line in enumerate(source.splitlines(), start=1):
        for item in parse_line(raw_line, idx):
            match item:
                case Directive(kind="include", value=include_target):
                    include_path = resolve_include_path(include_target, path, include_dirs)
                    statements.extend(parse_file(include_path, include_dirs, seen))
                case _:
                    statements.append(item)

    return statements
