"""Phase 0 smoke tests for package import and logging setup."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra import __version__
from netra.utils.logging_config import setup_logging


def test_package_version_defined() -> None:
    assert isinstance(__version__, str)
    assert len(__version__) > 0


def test_setup_logging_creates_log_file(tmp_path: Path) -> None:
    log_path = tmp_path / "test_netra.log"
    logger = setup_logging(log_file=log_path)
    logger.info("Phase 0 smoke log entry")
    for handler in logger.handlers:
        handler.flush()
    assert log_path.exists()
    assert "Phase 0 smoke log entry" in log_path.read_text(encoding="utf-8")
