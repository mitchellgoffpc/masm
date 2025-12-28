import argparse
import sys
from pathlib import Path

from mspasm.assemble import assemble
from mspasm.lex import parse_file
from mspasm.hex import format_intel_hex

def main() -> None:
    parser = argparse.ArgumentParser(description="MSP430 assembler")
    parser.add_argument("inputs", nargs="+", help="Assembly source files")
    parser.add_argument("-o", "--output", help="Write hex output to file (defaults to stdout)")
    parser.add_argument("-I", dest="include", action="append", default=[], help="Add an include search path")
    args = parser.parse_args()

    try:
        include_dirs = [Path(path) for path in args.include]
        statements, seen = [], set()
        for path in args.inputs:
            statements.extend(parse_file(Path(path), include_dirs, seen=seen))
    except ValueError as exc:
        sys.exit(f"Lex error: {exc}")
    except OSError as exc:
        sys.exit(f"Failed to read sources: {exc}")

    try:
        sections = assemble(statements)
    except ValueError as exc:
        sys.exit(f"Assembly error: {exc}")

    output_text = format_intel_hex(sections)
    if args.output:
        Path(args.output).write_text(output_text)
    else:
        print(output_text)


if __name__ == "__main__":
    main()
