"""Command-line interface for the variant 29 configuration translator."""

import argparse
import sys
from pathlib import Path

from translator import ConfigError, translate


def main():
    """Read stdin and write the resulting XML to the requested file."""
    parser = argparse.ArgumentParser(
        description="Преобразует учебную конфигурацию из stdin в XML.",
    )
    parser.add_argument(
        "-o", "--output", type=Path, required=True, metavar="FILE",
        help="путь к выходному XML-файлу",
    )
    arguments = parser.parse_args()

    try:
        source = sys.stdin.buffer.read().decode("utf-8")
        tree = translate(source)
        tree.write(arguments.output, encoding="utf-8", xml_declaration=True)
    except (ConfigError, OSError, UnicodeError, RecursionError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
