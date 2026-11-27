"""Error types for RIMP. One per phase, so tests and the CLI can tell them apart."""


class RimpError(Exception):
    """Base class. `line` is a 1-based source line (or None if unknown)."""

    def __init__(self, message, line=None):
        self.message = message
        self.line = line
        super().__init__(self.__str__())

    def __str__(self):
        if self.line:
            return f"line {self.line}: {self.message}"
        return self.message


class ParseError(RimpError):
    """The source text is not a syntactically valid RIMP program."""


class StaticError(RimpError):
    """The program parses but violates a static well-formedness rule."""


class RunError(RimpError):
    """The program is stuck at run time (e.g. division by zero)."""
