import os
from pathlib import Path

import pytest

os.environ.setdefault("MPLBACKEND", "Agg")

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "sample" / "Seisuimaru2407" / "raw_data"


@pytest.fixture(scope="session")
def sample_dir() -> Path:
    return SAMPLE_DIR


@pytest.fixture(scope="session")
def sample_files() -> list[Path]:
    return sorted(SAMPLE_DIR.glob("F*S*.CSV"))


@pytest.fixture(scope="session")
def sample_file(sample_files) -> Path:
    # F2024061806S1101771.CSV
    return sample_files[0]
