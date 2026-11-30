"""Typed, named Rune declarations loaded from individual TOML files."""

import tomllib
from abc import ABC
from dataclasses import dataclass
from pathlib import Path
from typing import Self


@dataclass(frozen=True)
class Rune(ABC):
    name: str

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("A Rune requires a nonempty name")

    @classmethod
    def load(cls, path: Path) -> Self:
        """Load one declaration using this Rune class's fields."""
        with path.open("rb") as stream:
            fields = tomllib.load(stream)
        try:
            return cls(**fields)
        except TypeError as exc:
            raise ValueError(f"Invalid {cls.__name__} fields in {path}: {exc}") from exc
