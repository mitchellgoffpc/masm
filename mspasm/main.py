import argparse
import sys
from pathlib import Path

from mspasm.assemble import assemble
from mspasm.lex import parse_source
from mspasm.hex import format_intel_hex

def main() -> None:
    parser = argparse.ArgumentParser(description="MSP430 assembler")
    parser.add_argument("inputs", nargs="+", help="Assembly source files")
    parser.add_argument("-o", "--output", help="Write hex output to file (defaults to stdout)")
    args = parser.parse_args()

    statements = []
    try:
        for path in args.inputs:
            statements.extend(parse_source(Path(path).read_text()))
    except OSError as exc:
        sys.exit(f"Failed to read sources: {exc}")

    try:
        words = assemble(statements)
    except ValueError as exc:
        sys.exit(f"Assembly error: {exc}")

    output_text = format_intel_hex(words)
    if args.output:
        Path(args.output).write_text(output_text)
    else:
        print(output_text)


if __name__ == "__main__":
    main()
