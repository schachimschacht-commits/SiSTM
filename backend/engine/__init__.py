"""FIDE Dutch-system pairing engine.

Pure, stateless and GUI-free: input `TournamentState`, output `List[Pairing]`.
Must never import from backend.state, backend.bridge, frontend or PySide6.
"""
