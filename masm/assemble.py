from masm.types import Definition, Directive, Instruction, Label, Operand, Program, RegisterOperand, ConstantOperand, Operation, Expression

DOUBLE_OPCODES = {
    "mov": 0x4000,
    "add": 0x5000,
    "addc": 0x6000,
    "subc": 0x7000,
    "sub": 0x8000,
    "cmp": 0x9000,
    "dadd": 0xA000,
    "bit": 0xB000,
    "bic": 0xC000,
    "bis": 0xD000,
    "xor": 0xE000,
    "and": 0xF000,
}

SINGLE_OPCODES = {
    "rrc": 0x1000,
    "swpb": 0x1080,
    "rra": 0x1100,
    "sxt": 0x1180,
    "push": 0x1200,
    "call": 0x1280,
    "reti": 0x1300,
}

JUMP_OPCODES = {
    "jne": 0x2000,
    "jnz": 0x2000,
    "jeq": 0x2400,
    "jz": 0x2400,
    "jnc": 0x2800,
    "jlo": 0x2800,
    "jc": 0x2C00,
    "jhs": 0x2C00,
    "jn": 0x3000,
    "jge": 0x3400,
    "jl": 0x3800,
    "jmp": 0x3C00,
}

ALIASES = {
    "adc": lambda instr: Instruction("addc", [ConstantOperand(value=0), instr.operands[0]], instr.byte_mode, instr.line),
    "br": lambda instr: Instruction("mov", [instr.operands[0], RegisterOperand(reg=0)], instr.byte_mode, instr.line),  # PC = R0
    "clrc": lambda instr: Instruction("bic", [ConstantOperand(value=1), RegisterOperand(reg=2)], instr.byte_mode, instr.line),  # SR = R2
    "clrn": lambda instr: Instruction("bic", [ConstantOperand(value=4), RegisterOperand(reg=2)], instr.byte_mode, instr.line),
    "clrz": lambda instr: Instruction("bic", [ConstantOperand(value=2), RegisterOperand(reg=2)], instr.byte_mode, instr.line),
    "clr": lambda instr: Instruction("mov", [ConstantOperand(value=0), instr.operands[0]], instr.byte_mode, instr.line),
    "dadc": lambda instr: Instruction("dadd", [ConstantOperand(value=0), instr.operands[0]], instr.byte_mode, instr.line),
    "dec": lambda instr: Instruction("sub", [ConstantOperand(value=1), instr.operands[0]], instr.byte_mode, instr.line),
    "decd": lambda instr: Instruction("sub", [ConstantOperand(value=2), instr.operands[0]], instr.byte_mode, instr.line),
    "dint": lambda instr: Instruction("bic", [ConstantOperand(value=8), RegisterOperand(reg=2)], instr.byte_mode, instr.line),
    "eint": lambda instr: Instruction("bis", [ConstantOperand(value=8), RegisterOperand(reg=2)], instr.byte_mode, instr.line),
    "inc": lambda instr: Instruction("add", [ConstantOperand(value=1), instr.operands[0]], instr.byte_mode, instr.line),
    "incd": lambda instr: Instruction("add", [ConstantOperand(value=2), instr.operands[0]], instr.byte_mode, instr.line),
    "inv": lambda instr: Instruction("xor", [ConstantOperand(value=0xFFFF), instr.operands[0]], instr.byte_mode, instr.line),
    "nop": lambda instr: Instruction("mov", [ConstantOperand(value=0), RegisterOperand(reg=3)], instr.byte_mode, instr.line),  # CG = R3
    "pop": lambda instr: Instruction("mov", [RegisterOperand(reg=1, autoinc=True), instr.operands[0]], instr.byte_mode, instr.line),  # SP+ = R1
    "ret": lambda instr: Instruction("mov", [RegisterOperand(reg=1, autoinc=True), RegisterOperand(reg=0)], instr.byte_mode, instr.line),
    "rla": lambda instr: Instruction("add", [instr.operands[0], instr.operands[0]], instr.byte_mode, instr.line),
    "rlc": lambda instr: Instruction("addc", [instr.operands[0], instr.operands[0]], instr.byte_mode, instr.line),
    "sbc": lambda instr: Instruction("subc", [ConstantOperand(value=0), instr.operands[0]], instr.byte_mode, instr.line),
    "set": lambda instr: Instruction("mov", [ConstantOperand(value=0xFFFF), instr.operands[0]], instr.byte_mode, instr.line),
    "setc": lambda instr: Instruction("bis", [ConstantOperand(value=1), RegisterOperand(reg=2)], instr.byte_mode, instr.line),
    "setn": lambda instr: Instruction("bis", [ConstantOperand(value=4), RegisterOperand(reg=2)], instr.byte_mode, instr.line),
    "setz": lambda instr: Instruction("bis", [ConstantOperand(value=2), RegisterOperand(reg=2)], instr.byte_mode, instr.line),
    "tst": lambda instr: Instruction("cmp", [ConstantOperand(value=0), instr.operands[0]], instr.byte_mode, instr.line),
}

def operand_extra_words(op: Operand, dest: bool) -> int:
    match op:
        case ConstantOperand():
            return 1  # absolute or immediate addressing
        case RegisterOperand(offset=int()):
            return 1  # indexed addressing
        case RegisterOperand(indirect=True) if dest:
            return 1  # treat indirect as indexed with zero offset for destination
        case _:
            return 0

def instruction_size_words(instr: Instruction) -> int:
    mnemonic = instr.mnemonic
    if mnemonic in JUMP_OPCODES:
        return 1
    if mnemonic in SINGLE_OPCODES:
        if not instr.operands:
            raise ValueError(f"{mnemonic} expects one operand on line {instr.line}")
        extra = operand_extra_words(instr.operands[0], dest=False)
        return 1 + extra
    if mnemonic in DOUBLE_OPCODES:
        if len(instr.operands) != 2:
            raise ValueError(f"{mnemonic} expects two operands on line {instr.line}")
        src_extra = operand_extra_words(instr.operands[0], dest=False)
        dst_extra = operand_extra_words(instr.operands[1], dest=True)
        return 1 + src_extra + dst_extra
    raise ValueError(f"Unknown mnemonic '{mnemonic}' on line {instr.line}")

def collect_labels(program: Program) -> dict[str, int]:
    labels: dict[str, int] = {}
    pc = 0
    for stmt in program:
        match stmt:
            case Label(name=name, line=line):
                if name in labels:
                    raise ValueError(f"Duplicate label '{name}' on line {line}")
                labels[name] = pc
            case Definition(name=name, value=value, line=line):
                if name in labels:
                    raise ValueError(f"Duplicate label '{name}' on line {line}")
                labels[name] = evaluate_expression(value, labels, 0, line)
            case Instruction() as instr:
                if instr.mnemonic in ALIASES:
                    instr = ALIASES[instr.mnemonic](instr)
                size_words = instruction_size_words(instr)
                pc += size_words * 2
            case Directive(kind="dw"):
                pc += 2
            case Directive(kind="org", value=int() as value):
                pc = value & 0xFFFF
    return labels


# Resolution helpers

def evaluate_expression(expr: Expression, labels: dict[str, int], pc_for_extra: int, line: int) -> int:
    match expr:
        case int() as value:
            return value & 0xFFFF
        case str() as label:
            if label not in labels:
                raise ValueError(f"Unknown label '{label}' on line {line}")
            return labels[label] & 0xFFFF
        case Operation(left=left, op=op, right=right):
            left_val = evaluate_expression(left, labels, pc_for_extra, line)
            right_val = evaluate_expression(right, labels, pc_for_extra, line)
            match op:
                case '|': return (left_val | right_val) & 0xFFFF
                case '&': return (left_val & right_val) & 0xFFFF
                case '+': return (left_val + right_val) & 0xFFFF
                case '-': return (left_val - right_val) & 0xFFFF
                case '*': return (left_val * right_val) & 0xFFFF
                case '/': return (left_val // right_val) & 0xFFFF if right_val != 0 else 0
                case '<<': return (left_val << right_val) & 0xFFFF
                case '>>': return (left_val >> right_val) & 0xFFFF
                case '^': return (left_val ^ right_val) & 0xFFFF
                case _: raise ValueError(f"Unknown operator '{op}' on line {line}")
        case _:
            raise ValueError(f"Invalid expression type on line {line}")

def resolve_constant_value(op: ConstantOperand, labels: dict[str, int], pc_for_extra: int, line: int) -> int:
    value = evaluate_expression(op.value, labels, pc_for_extra, line)
    if op.kind == 'relative':
        return (value - pc_for_extra) & 0xFFFF
    return value & 0xFFFF

def resolve_constant_address(op: Operand, labels: dict[str, int], line: int) -> int:
    match op:
        case ConstantOperand():
            return resolve_constant_value(op, labels, 0, line)
        case RegisterOperand():
            raise ValueError(f"Register operand cannot be resolved to a constant address on line {line}")
        case _:
            raise ValueError(f"Unknown operand type on line {line}")


# Encoding helpers

def encode_source_operand(op: Operand, pc_for_extra: int, labels: dict[str, int], line: int) -> tuple[int, int, list[int]]:
    match op:
        case RegisterOperand(reg=reg, offset=None, indirect=False, autoinc=False):
            return reg, 0, []  # register direct
        case RegisterOperand(reg=reg, offset=int() as offset, indirect=False, autoinc=False):
            return reg, 1, [offset]  # indexed
        case RegisterOperand(reg=reg, offset=None, indirect=True, autoinc=False):
            return reg, 2, []  # indirect
        case RegisterOperand(reg=reg, offset=None, indirect=False, autoinc=True):
            return reg, 3, []  # autoincrement
        case ConstantOperand(kind='absolute'):
            return 2, 1, [resolve_constant_value(op, labels, pc_for_extra, line)]  # absolute
        case ConstantOperand(kind='relative'):
            return 0, 1, [resolve_constant_value(op, labels, pc_for_extra, line)]  # relative
        case ConstantOperand(kind='immediate'):
            value = resolve_constant_value(op, labels, pc_for_extra, line)
            CONSTANTS = {4: (2, 2), 8: (2, 3), -1: (3, 3), 0: (3, 0), 1: (3, 1), 2: (3, 2)}
            if value in CONSTANTS:
                reg, As = CONSTANTS[value]
                return reg, As, []  # constant generator
            return 0, 3, [value & 0xFFFF]  # immediate
        case _:
            raise ValueError(f"Unsupported source operand on line {line}")

def encode_dest_operand(op: Operand, pc_for_extra: int, labels: dict[str, int], line: int) -> tuple[int, int, list[int]]:
    match op:
        case RegisterOperand(reg=reg, offset=None, indirect=False, autoinc=False):
            return reg, 0, []  # register direct
        case RegisterOperand(reg=reg, offset=int() as offset):
            return reg, 1, [offset]  # indexed
        case RegisterOperand(reg=reg, offset=None, indirect=True, autoinc=False):
            return reg, 1, [0]  # treat indirect as indexed with zero offset
        case RegisterOperand(reg=reg, offset=None, indirect=False, autoinc=True):
            return reg, 1, [0]  # treat autoinc as indexed with zero offset
        case ConstantOperand(kind='absolute'):
            return 2, 1, [resolve_constant_value(op, labels, pc_for_extra, line)]  # absolute
        case ConstantOperand(kind='relative'):
            return 0, 1, [resolve_constant_value(op, labels, pc_for_extra, line)]  # relative
        case _:
            raise ValueError(f"Unsupported destination operand for Ad encoding on line {line}")

def encode_jump(instr: Instruction, pc: int, labels: dict[str, int]) -> int:
    if len(instr.operands) != 1:
        raise ValueError(f"{instr.mnemonic} expects one operand on line {instr.line}")
    target = resolve_constant_address(instr.operands[0], labels, instr.line)
    offset_words = (target - (pc + 2) - 2) // 2
    if not -512 <= offset_words <= 511:
        raise ValueError(f"Jump target out of range on line {instr.line}")
    return JUMP_OPCODES[instr.mnemonic] | (offset_words & 0x03FF)

def encode_single(instr: Instruction, pc: int, labels: dict[str, int]) -> list[int]:
    if len(instr.operands) != 1:
        raise ValueError(f"{instr.mnemonic} expects one operand on line {instr.line}")
    reg, As, extra = encode_source_operand(instr.operands[0], pc + 2, labels, instr.line)
    bw = 1 if instr.byte_mode else 0
    word = SINGLE_OPCODES[instr.mnemonic] | (bw << 6) | (As << 4) | reg
    return [word, *extra]

def encode_double(instr: Instruction, pc: int, labels: dict[str, int]) -> list[int]:
    src, dst = instr.operands
    src_reg, As, src_extra = encode_source_operand(src, pc + 2, labels, instr.line)
    dst_reg, Ad, dst_extra = encode_dest_operand(dst, pc + 2 + len(src_extra) * 2, labels, instr.line)
    bw = 1 if instr.byte_mode else 0
    word = DOUBLE_OPCODES[instr.mnemonic] | (src_reg << 8) | (Ad << 7) | (bw << 6) | (As << 4) | dst_reg
    return [word, *src_extra, *dst_extra]

def encode_instruction(instr: Instruction, pc: int, labels: dict[str, int]) -> list[int]:
    mnemonic = instr.mnemonic
    if mnemonic in JUMP_OPCODES:
        return [encode_jump(instr, pc, labels)]
    if mnemonic in SINGLE_OPCODES:
        return encode_single(instr, pc, labels)
    if mnemonic in DOUBLE_OPCODES:
        return encode_double(instr, pc, labels)
    raise ValueError(f"Unknown mnemonic '{mnemonic}' on line {instr.line}")


# Assembler

def assemble(program: Program) -> dict[int, list[int]]:
    labels = collect_labels(program)
    sections = {}
    current_words = []
    current_start = 0
    pc = 0

    for statement in program:
        match statement:
            case Instruction():
                if statement.mnemonic in ALIASES:
                    statement = ALIASES[statement.mnemonic](statement)
                encoded = encode_instruction(statement, pc, labels)
                current_words.extend(encoded)
                pc += len(encoded) * 2
            case Directive(kind="dw", value=value):
                resolved_value = evaluate_expression(value, labels, pc, statement.line)
                current_words.append(resolved_value)
                pc += 2
            case Directive(kind="org", value=int() as value):
                if current_words:
                    sections[current_start] = current_words
                    current_words = []
                pc = current_start = value & 0xFFFF

    if current_words:
        sections[current_start] = current_words
    return sections
