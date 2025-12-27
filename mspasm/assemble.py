from mspasm.types import Definition, Instruction, Label, Operand, Program

DOUBLE_OPCODES: dict[str, int] = {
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

SINGLE_OPCODES: dict[str, int] = {
    "rrc": 0x1000,
    "swpb": 0x1080,
    "rra": 0x1100,
    "sxt": 0x1180,
    "push": 0x1200,
    "call": 0x1280,
    "reti": 0x1300,
}

JUMP_OPCODES: dict[str, int] = {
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

def operand_extra_words(op: Operand, dest: bool) -> int:
    if op.kind in {"immediate", "indexed", "symbolic", "absolute"}:
        return 1
    if dest and op.kind in {"indirect", "autoinc"}:
        return 1  # treat as indexed with zero offset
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
                labels[name] = value & 0xFFFF
            case Instruction() as instr:
                size_words = instruction_size_words(instr)
                pc += size_words * 2
    return labels


# Encoding helpers

def encode_instruction(instr: Instruction, pc: int, labels: dict[str, int]) -> list[int]:
    mnemonic = instr.mnemonic
    if mnemonic in JUMP_OPCODES:
        return [encode_jump(instr, pc, labels)]
    if mnemonic in SINGLE_OPCODES:
        return encode_single(instr, pc, labels)
    if mnemonic in DOUBLE_OPCODES:
        return encode_double(instr, pc, labels)
    raise ValueError(f"Unknown mnemonic '{mnemonic}' on line {instr.line}")

def encode_jump(instr: Instruction, pc: int, labels: dict[str, int]) -> int:
    if len(instr.operands) != 1:
        raise ValueError(f"{instr.mnemonic} expects one operand on line {instr.line}")
    target = resolve_operand_address(instr.operands[0], labels, instr.line)
    offset_words = (target - (pc + 2)) // 2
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
    word = (
        DOUBLE_OPCODES[instr.mnemonic]
        | (src_reg << 8)
        | (Ad << 7)
        | (bw << 6)
        | (As << 4)
        | dst_reg
    )
    return [word, *src_extra, *dst_extra]

def encode_dest_operand(op: Operand, pc_for_extra: int, labels: dict[str, int], line: int) -> tuple[int, int, list[int]]:
    if op.kind == "reg":
        return op.reg or 0, 0, []
    if op.kind in {"indexed", "indirect"}:
        return op.reg or 0, 1, [op.offset or 0]
    if op.kind == "symbolic":
        return 0, 1, [resolve_label(op, labels, pc_for_extra, line)]
    if op.kind == "absolute":
        return 2, 1, [resolve_absolute(op, labels, pc_for_extra, line)]
    raise ValueError(f"Unsupported destination operand for Ad encoding on line {line}")

def encode_source_operand(op: Operand, pc_for_extra: int, labels: dict[str, int], line: int) -> tuple[int, int, list[int]]:
    if op.kind == "reg":
        return op.reg or 0, 0, []
    if op.kind == "indexed":
        return op.reg or 0, 1, [op.offset or 0]
    if op.kind == "symbolic":
        return 0, 1, [resolve_label(op, labels, pc_for_extra, line)]
    if op.kind == "absolute":
        return 2, 1, [resolve_absolute(op, labels, pc_for_extra, line)]
    if op.kind == "indirect":
        return op.reg or 0, 2, []
    if op.kind == "autoinc":
        return op.reg or 0, 3, []
    if op.kind == "immediate":
        return 0, 3, [resolve_immediate(op, labels, line)]
    raise ValueError(f"Unsupported source operand on line {line}")


# Resolution helpers

def resolve_label(op: Operand, labels: dict[str, int], pc_for_extra: int, line: int) -> int:
    if op.label is None:
        raise ValueError(f"Missing label for operand on line {line}")
    if op.label not in labels:
        raise ValueError(f"Unknown label '{op.label}' on line {line}")
    target = labels[op.label]
    return (target - pc_for_extra) & 0xFFFF

def resolve_absolute(op: Operand, labels: dict[str, int], pc_for_extra: int, line: int) -> int:
    if op.label is not None:
        if op.label not in labels:
            raise ValueError(f"Unknown label '{op.label}' on line {line}")
        return labels[op.label] & 0xFFFF
    if op.value is None:
        raise ValueError(f"Absolute operand missing value on line {line}")
    return op.value & 0xFFFF

def resolve_immediate(op: Operand, labels: dict[str, int], line: int) -> int:
    if op.label is not None:
        if op.label not in labels:
            raise ValueError(f"Unknown label '{op.label}' on line {line}")
        return labels[op.label] & 0xFFFF
    if op.value is None:
        raise ValueError(f"Immediate operand missing value on line {line}")
    return op.value & 0xFFFF

def resolve_operand_address(op: Operand, labels: dict[str, int], line: int) -> int:
    if op.label is not None:
        if op.label not in labels:
            raise ValueError(f"Unknown label '{op.label}' on line {line}")
        return labels[op.label]
    if op.value is None:
        raise ValueError(f"Missing branch target on line {line}")
    return op.value


# Assembler

def assemble(program: Program) -> list[int]:
    labels = collect_labels(program)
    words: list[int] = []
    pc = 0
    for statement in program:
        if isinstance(statement, Instruction):
            encoded = encode_instruction(statement, pc, labels)
            words.extend(encoded)
            pc += len(encoded) * 2
    return words
