"""Fixtures compartilhadas — isolamento dos testes (TASK-004).

A suíte roda sobre diretórios temporários (BRAIN_DIR apontando para tmp_path);
nunca remove o brain/ real.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
src_path = str(PROJECT_ROOT / "src")
if src_path not in sys.path:
    sys.path.insert(0, src_path)
