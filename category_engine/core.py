from dataclasses import dataclass

@dataclass(frozen=True)
class Generator:
    id: str
    source: str
    target: str

@dataclass(frozen=True)
class Path:
    source: str
    target: str
    arrows: tuple[str, ...] = ()

class FreeCategory:
    """Free category on a typed graph; paths are lazy, not exhaustively stored."""
    def __init__(self):
        self.objects = set()
        self.generators = {}

    def add_object(self, id):
        if not isinstance(id, str) or not id: raise ValueError('Invalid object ID')
        self.objects.add(id)

    def add_generator(self, g):
        if g.source not in self.objects or g.target not in self.objects:
            raise ValueError('Unknown boundary')
        if g.id in self.generators: raise ValueError('Duplicate generator')
        self.generators[g.id] = g
        return Path(g.source, g.target, (g.id,))

    def identity(self, obj):
        if obj not in self.objects: raise ValueError('Unknown object')
        return Path(obj, obj)

    def validate(self, p):
        if p.source not in self.objects or p.target not in self.objects: raise ValueError('Unknown object')
        current = p.source
        for id in p.arrows:
            g = self.generators.get(id)
            if g is None or g.source != current: raise ValueError('Invalid path')
            current = g.target
        if current != p.target: raise ValueError('Invalid target')

    def compose(self, g, f):
        self.validate(f); self.validate(g)
        if f.target != g.source: raise ValueError('Noncomposable paths')
        return Path(f.source, g.target, f.arrows + g.arrows)
