import sys
from datetime import datetime

import pandas as pd
import pytest

from bsod2.cli import main


def run(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["bsod2", *map(str, args)])
    main()


def test_cli_directory(monkeypatch, sample_dir, tmp_path):
    out = tmp_path / "out"
    run(monkeypatch, sample_dir, out)
    files = sorted(out.glob("*.csv"))
    assert len(files) == 8
    assert "Prs" in pd.read_csv(files[0]).columns


def test_cli_interp(monkeypatch, sample_file, tmp_path):
    run(monkeypatch, sample_file, tmp_path, "--interp", "p")
    df = pd.read_csv(tmp_path / "1101771.csv")
    assert df["Height"].notna().all()
    assert df["Prs"].is_monotonic_decreasing


def test_cli_missing_input(monkeypatch, tmp_path, capsys):
    with pytest.raises(SystemExit) as e:
        run(monkeypatch, tmp_path / "missing", tmp_path / "out")
    assert e.value.code == 2
    assert "No such file or directory" in capsys.readouterr().err


@pytest.mark.parametrize("same_launch_time", [False, True])
def test_cli_preserves_profiles_with_duplicate_sonde_numbers(
    monkeypatch, write_raw_sonde, tmp_path, same_launch_time
):
    for i in range(3):
        write_raw_sonde(
            [{"Temp0": str(20.0 + i)}],
            launch_time=datetime(2024, 6, 18, 6 if same_launch_time else 6 + i),
            name=f"F202406180{i}S1101771.CSV",
        )
    out = tmp_path / "out"
    with pytest.warns(UserWarning, match="appear in more than one file"):
        run(monkeypatch, tmp_path, out)
    files = sorted(out.glob("*.csv"))
    assert len(files) == 3
    assert sorted(pd.read_csv(f).loc[0, "Tmp"] for f in files) == [20., 21., 22.]
    if same_launch_time:
        assert {f.name for f in files} == {
            "1101771_20240618T060000.csv",
            "1101771_20240618T060000_2.csv",
            "1101771_20240618T060000_3.csv",
        }
    else:
        assert {f.name for f in files} == {
            f"1101771_20240618T{hour:02d}0000.csv" for hour in [6, 7, 8]
        }
