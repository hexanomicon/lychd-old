"""The starter's process configuration."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Self


@dataclass(frozen=True)
class Settings:
    runes_dir: Path

    @classmethod
    def load(cls, path: Path | None = None) -> Self:
        """Resolve the Rune directory relative to the selected configuration file."""
        if path is None:
            return cls(runes_dir=Path.cwd() / "runes")
        with path.open("rb") as stream:
            settings = tomllib.load(stream)
        unknown = settings.keys() - {"runes_dir"}
        if unknown:
            raise ValueError(f"Unknown settings: {', '.join(sorted(unknown))}")
        runes_dir = settings.get("runes_dir", "runes")
        if not isinstance(runes_dir, str) or not runes_dir.strip():
            raise ValueError("runes_dir must be a nonempty path string")
        return cls(runes_dir=(path.parent / runes_dir).resolve())
