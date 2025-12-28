import itertools

def checksum(record_bytes: list[int]) -> int:
    total = sum(record_bytes) & 0xFF
    return (-total) & 0xFF

def  words_to_bytes(words: list[int]) -> list[int]:
    return list(itertools.chain.from_iterable((word & 0xFF, (word >> 8) & 0xFF) for word in words))

def format_intel_hex(sections: dict[int, list[int]], bytes_per_record: int = 16) -> str:
    assert bytes_per_record >= 0, "bytes_per_record must be positive"

    records = []
    for start_address in sorted(sections.keys()):
        data = words_to_bytes(sections[start_address])
        for offset in range(0, len(data), bytes_per_record):
            chunk = data[offset : offset + bytes_per_record]
            addr = start_address + offset
            record = [len(chunk), (addr >> 8) & 0xFF, addr & 0xFF, 0x00, *chunk]
            records.append(":" + "".join(f"{byte:02X}" for byte in [*record, checksum(record)]))

    records.append(":00000001FF")  # End-of-file record
    return "\n".join(records)
