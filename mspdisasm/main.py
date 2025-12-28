import argparse
import sys
from pathlib import Path

from mspdisasm.disassemble import disassemble
from mspdisasm.hex import decode_intel_hex

def main() -> None:
    parser = argparse.ArgumentParser(description="MSP430 disassembler")
    parser.add_argument("input", nargs="?", help="Intel HEX file to decode (or read from stdin if not provided)")
    args = parser.parse_args()

    try:
        if args.input:
            hex_content = Path(args.input).read_text()
        else:
            hex_content = sys.stdin.read()
        sections = decode_intel_hex(hex_content)
    except ValueError as exc:
        sys.exit(f"Failed to parse hex file: {exc}")
    except OSError as exc:
        sys.exit(f"Failed to read hex file: {exc}")

    try:
        assembly = {start: '\n'.join(disassemble(section, start)) for start, section in sections.items()}
    except ValueError as exc:
        sys.exit(f"Disassembly error: {exc}")

    for start, chunk in assembly.items():
        print(f'.org 0x{start:04x}\n{chunk}\n')


if __name__ == "__main__":
    main()
