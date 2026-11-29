import sys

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
