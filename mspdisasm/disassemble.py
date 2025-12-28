from mspasm.assemble import DOUBLE_OPCODES, JUMP_OPCODES, SINGLE_OPCODES

DOUBLE_BASES = {code: name for name, code in DOUBLE_OPCODES.items()}
SINGLE_BASES = {code & 0xFF80: name for name, code in SINGLE_OPCODES.items()}
JUMP_BASES = {code: name for name, code in JUMP_OPCODES.items()}


def format_word(value: int) -> str:
    return f"0x{value & 0xFFFF:04x}"

def source_operand(reg: int, As: int, extra: int | None) -> tuple[str, int]:
    if reg == 3:
        return ['#0', '#1', '#2', '#-1'][As], 0
    if reg == 2 and As in (2, 3):
        return {2: '#4', 3: '#8'}[As], 0
    if As == 0:
        return f"r{reg}", 0
    if As == 1:
        if extra is None:
            raise ValueError("Missing extra word for indexed/absolute source")
        if reg == 2:
            return f"&{format_word(extra)}", 1
        return f"{format_word(extra)}(r{reg})", 1
    if As == 2:
        return f"@r{reg}", 0
    if As == 3:
        if reg == 0:
            if extra is None:
                raise ValueError("Missing extra word for immediate")
            return f"#{format_word(extra)}", 1
        return f"@r{reg}+", 0
    return f"r{reg}", 0

def dest_operand(reg: int, Ad: int, extra: int | None) -> tuple[str, int]:
    if Ad == 0:
        return f"r{reg}", 0
    if extra is None:
        raise ValueError("Missing extra word for destination")
    if reg == 2:
        return f"&{format_word(extra)}", 1
    if reg == 0:
        return f"{format_word(extra)}(r0)", 1
    if extra == 0:
        return f"@r{reg}", 1
    return f"{format_word(extra)}(r{reg})", 1


# Dissassembly helpers

def disassemble_jump(word: int, pc: int) -> str:
    base = word & 0xFC00
    if not (mnemonic := JUMP_BASES.get(base)):
        raise ValueError(f"Invalid opcode: 0x{word:04x}")
    offset = word & 0x03FF
    if offset & 0x0200:
        offset -= 0x0400
    target = (pc + 2 + offset * 2) & 0xFFFF
    return f"{mnemonic} {format_word(target)}"

def disassemble_single(words: list[int], idx: int) -> tuple[str, int]:
    word = words[idx]
    base = word & 0xFF80
    if not (mnemonic := SINGLE_BASES.get(base)):
        raise ValueError(f"Invalid opcode: 0x{word:04x}")
    if mnemonic == "reti":
        return "reti", 1

    bw = (word >> 6) & 0x1
    As = (word >> 4) & 0x3
    reg = word & 0xF

    extra_needed = 1 if (As == 1 and reg != 3) or (As == 3 and reg == 0) else 0
    extra_word = words[idx + 1] if extra_needed and idx + 1 < len(words) else None
    operand, consumed = source_operand(reg, As, extra_word)
    suffix = ".b" if bw else ".w"
    return f"{mnemonic}{suffix} {operand}", 1 + consumed

def disassemble_double(words: list[int], idx: int) -> tuple[str, int]:
    word = words[idx]
    base = word & 0xF000
    if not (mnemonic := DOUBLE_BASES.get(base)):
        raise ValueError(f"Invalid opcode: 0x{word:04x}")

    src_reg = (word >> 8) & 0xF
    Ad = (word >> 7) & 0x1
    bw = (word >> 6) & 0x1
    As = (word >> 4) & 0x3
    dst_reg = word & 0xF

    src_extra_needed = (As == 1 and src_reg != 3) or (As == 3 and src_reg == 0)
    dst_extra_needed = Ad == 1
    src_extra = words[idx + 1] if src_extra_needed and idx + 1 < len(words) else None
    dst_offset = 1 + (1 if src_extra_needed else 0)
    dst_extra = words[idx + dst_offset] if dst_extra_needed and idx + dst_offset < len(words) else None

    src_operand, src_consumed = source_operand(src_reg, As, src_extra)
    dst_operand, dst_consumed = dest_operand(dst_reg, Ad, dst_extra)
    suffix = ".b" if bw else ".w"
    return f"{mnemonic}{suffix} {src_operand}, {dst_operand}", 1 + src_consumed + dst_consumed


# Disassemble

def disassemble(words: list[int], start_address: int = 0) -> list[str]:
    lines: list[str] = []
    idx = 0
    while idx < len(words):
        pc = start_address + idx * 2
        word = words[idx]

        if (word & 0xF000) in (0x2000, 0x3000):
            jump = disassemble_jump(word, pc)
            lines.append(jump.ljust(32) + f'  ; 0x{word:04x}')
            idx += 1

        elif (word & 0xF000) == 0x1000:
            single = disassemble_single(words, idx)
            text, consumed = single
            lines.append(text.ljust(32) + f'  ; 0x{word:04x}')
            idx += consumed

        elif (word & 0xF000) >= 0x4000:
            double = disassemble_double(words, idx)
            text, consumed = double
            lines.append(text.ljust(32) + f'  ; 0x{word:04x}')
            idx += consumed

        else:
            lines.append(f".dw {format_word(word)}")
            idx += 1

    return lines
