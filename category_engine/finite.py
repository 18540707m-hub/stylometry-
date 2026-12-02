from dataclasses import dataclass
import math

@dataclass(frozen=True)
class FiniteMap:
    """Total function between explicit finite sets of hashable values."""
    domain: frozenset
    codomain: frozenset
    pairs: frozenset

    def __post_init__(self):
        d = dict(self.pairs)
        if len(d) != len(self.pairs) or set(d) != self.domain or not set(d.values()) <= self.codomain:
            raise ValueError('Not a total function of the declared type')

    @classmethod
    def identity(cls, s):
        s = frozenset(s)
        return cls(s,s,frozenset((x,x) for x in s))

    def compose(self, f):
        if f.codomain != self.domain: raise ValueError('Incompatible sets')
        d = dict(self.pairs)
        return FiniteMap(f.domain,self.codomain,frozenset((x,d[y]) for x,y in f.pairs))

def compare(f, g):
    """Exact finite-map equality and numerical RMSE, not a formal 2-cell."""
    if (f.domain,f.codomain) != (g.domain,g.codomain): raise ValueError('Nonparallel maps')
    a,b = dict(f.pairs),dict(g.pairs)
    rmse = None
    if a and all(type(v) in (int,float) and math.isfinite(v) for v in (*a.values(),*b.values())):
        rmse = math.sqrt(sum((a[x]-b[x])**2 for x in a)/len(a))
    return {'exact': f == g, 'rmse': rmse, 'sample_size':len(a)}
