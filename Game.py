from dataclasses import dataclass

@dataclass
class Game:
    """A single game in a round"""
    white: str
    black: str
    result: str = None