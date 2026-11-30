"""An Animator binds a Rune declaration to a runtime's Connector."""

from abc import ABC, abstractmethod

from lychd.runes import Rune


class Connector(ABC):
    """The protocol-facing side of an addressable runtime."""

    @property
    @abstractmethod
    def base_url(self) -> str:
        """Return the runtime endpoint."""


class Animator[R: Rune, C: Connector](ABC):
    """A runtime handle retaining its source declaration and its connector."""

    @property
    @abstractmethod
    def rune(self) -> R:
        """Return the Rune from which this handle was constructed."""

    @property
    @abstractmethod
    def connector(self) -> C:
        """Return the protocol-facing runtime handle."""

    @property
    def name(self) -> str:
        return self.rune.name
