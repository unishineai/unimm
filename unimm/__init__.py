"""Allow python -m unimm in a source checkout without installation."""
from pathlib import Path

__path__ = [str(Path(__file__).resolve().parents[1] / "src" / "unimm")]
