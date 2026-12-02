from dataclasses import dataclass

@dataclass(frozen=True)
class Cell:
    id: str
    dimension: int
    source: str | None = None
    target: str | None = None
    kind: str = 'candidate'
    evidence: tuple[str, ...] = ()

class CellStore:
    """Globular set of declared cells; not a higher category."""
    def __init__(self): self.cells = {}

    def add(self, c):
        if c.id in self.cells or c.dimension < 0: raise ValueError('Invalid cell')
        if c.dimension == 0:
            if c.source is not None or c.target is not None: raise ValueError('0-cell has boundary')
        else:
            s, t = self.cells.get(c.source), self.cells.get(c.target)
            if s is None or t is None or s.dimension != c.dimension-1 or t.dimension != c.dimension-1:
                raise ValueError('Invalid boundary dimension')
            if c.dimension >= 2 and (s.source,s.target) != (t.source,t.target):
                raise ValueError('Nonparallel boundaries')
        self.cells[c.id] = c
        return c
