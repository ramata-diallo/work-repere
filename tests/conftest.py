"""Configuration commune des tests : rend src/ importable."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))


def load_step(filename: str):
    """Importe un script dont le nom commence par un chiffre (ex. 02_nettoyage.py)."""
    spec = importlib.util.spec_from_file_location(filename[:-3], ROOT / "src" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
