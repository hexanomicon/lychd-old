"""Read the selected configuration and report its Rune directory."""

import argparse
from pathlib import Path

from lychd.config import Settings


def main() -> None:
    parser = argparse.ArgumentParser(prog="lychd", description=__doc__)
    parser.add_argument("--config", type=Path, help="path to a TOML configuration file")
    args = parser.parse_args()
    try:
        settings = Settings.load(args.config)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"lychd: {exc}\n")
    print(settings.runes_dir)


if __name__ == "__main__":
    main()
