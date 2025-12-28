def parse_record(line: str) -> tuple[int, int, int, list[int]]:
    if not line.startswith(":"):
        raise ValueError(f"Invalid record: {line!r}")

    try:
        length = int(line[1:3], 16)
        address = int(line[3:7], 16)
        record_type = int(line[7:9], 16)
        data = [int(line[9 + i : 11 + i], 16) for i in range(0, length * 2, 2)]
        checksum = int(line[9 + length * 2 : 11 + length * 2], 16)
    except ValueError as exc:
        raise ValueError(f"Malformed record: {line!r}") from exc

    record_bytes = [length, (address >> 8) & 0xFF, address & 0xFF, record_type, *data]
    if (sum(record_bytes) + checksum) & 0xFF:
        raise ValueError(f"Checksum mismatch for record: {line!r}")

    return length, address, record_type, data


def decode_intel_hex(text: str) -> dict[int, list[int]]:
    base = 0
    records = {}

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue

        length, address, record_type, data = parse_record(line)
        if record_type == 0x00:  # data
            if base + address in records:
                raise ValueError(f"Conflicting data at address 0x{base + address:08X}")
            if length % 2 != 0:
                raise ValueError(f"Unpaired byte at address 0x{base + address:08X}")
            records[base + address] = data
        elif record_type == 0x01:  # EOF
            break
        elif record_type == 0x02:  # extended segment address
            if length != 2:
                raise ValueError("Invalid extended segment address record")
            base = ((data[0] << 8) | data[1]) << 4
        elif record_type == 0x04:  # extended linear address
            if length != 2:
                raise ValueError("Invalid extended linear address record")
            base = ((data[0] << 8) | data[1]) << 16
        else:
            raise ValueError(f"Unsupported record type {record_type}")

    sections = {}
    current_start = 0
    current_section = []
    for addr in sorted(records.keys()):
        data = records[addr]
        if addr < current_start + len(current_section):
            raise ValueError(f"Overlapping data at address 0x{addr:08X}")
        elif addr == current_start + len(current_section):
            current_section.extend(data)
        else:
            if current_section:
                sections[current_start] = current_section
            current_start = addr
            current_section = data[:]

    if current_section:
        sections[current_start] = current_section

    word_sections = {}
    for addr, data in sections.items():
        word_sections[addr] = [data[i] | (data[i + 1] << 8) for i in range(0, len(data), 2)]
    return word_sections
