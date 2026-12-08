# La SD del Pi5 tiene archivos corruptos (EBADMSG). Un egg-info ilegible no debe tumbar los nodos.
import importlib.metadata as _m
_orig = _m.PathDistribution.read_text
def _read_text(self, filename):
    try:
        return _orig(self, filename)
    except OSError:
        return None
_m.PathDistribution.read_text = _read_text
