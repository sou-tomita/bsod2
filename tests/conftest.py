import os
from datetime import datetime, timedelta
import io
from pathlib import Path

import pandas as pd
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


@pytest.fixture
def write_raw_sonde(sample_file, tmp_path):
    """Write controlled observations with the sample file's raw CSV layout."""

    lines = sample_file.read_text().splitlines()
    sample = pd.read_csv(io.StringIO("\n".join(lines[6:])), dtype=str)
    sample.columns = sample.columns.str.replace(" ", "")
    template = sample.loc[sample["ST"] == "7"].iloc[0].to_dict()
    time_col = sample.columns[0]

    def write(
        records,
        *,
        sonde_no="1101771",
        launch_time=datetime(2024, 6, 18, 6, 1, 42),
        name="raw.CSV",
    ):
        header = lines[:6]
        fields = header[0].split(",")
        fields[1] = sonde_no
        fields[4:6] = [
            launch_time.strftime("%Y/%m/%d"), launch_time.strftime("%H:%M:%S")
        ]
        header[0] = ",".join(fields)
        rows = []
        for i, record in enumerate(records):
            row = {
                **template,
                time_col: (launch_time + timedelta(seconds=i)).strftime("%H:%M:%S"),
                "ST": "7",
                "RE": "0",
                "SondeN": sonde_no,
                "GF": "4",
                "N": "8",
                "V": "0",
                "FE": "0000",
                "FCnt": str(2 * i),
                "Press0": str(1000.0 - i),
                "Temp0": "20.0",
                "Humi0": "50.0",
                "Height": str(100.0 + 10 * i),
            }
            row.update({time_col if k == "Time" else k: v for k, v in record.items()})
            rows.append(row)
        path = tmp_path / name
        path.write_text(
            "\n".join(header) + "\n"
            + pd.DataFrame(rows, columns=sample.columns).to_csv(index=False)
        )
        return path

    return write
