import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(RAIZ / 'vendor' / 'granprix' / 'pc-race'))   # contrato del curso
