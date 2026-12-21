"""Pytest konfigurácia – zabezpečí import balíka `src` a spoľahlivý dočasný priečinok."""

import sys
import tempfile
from pathlib import Path
from typing import Iterator

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture
def work_dir() -> Iterator[Path]:
    """Vytvorí izolovaný dočasný priečinok v rámci `.pytest_cache` (spoľahlivé aj na Windows)."""
    base = PROJECT_ROOT / ".pytest_cache" / "tmp"
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        yield Path(tmp)
