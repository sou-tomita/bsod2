import numpy as np
import pandas as pd
import pytest

from bsod2 import Sondeset
from bsod2.sonde import Sonde

N_SAMPLES = 8


@pytest.fixture(scope="module")
def ss_raw(sample_dir):
    return Sondeset(sample_dir)


@pytest.fixture(scope="module")
def ss_z(sample_dir):
    return Sondeset(sample_dir, interp="z")


@pytest.fixture(scope="module")
def ss_p(sample_dir):
    return Sondeset(sample_dir, interp="p")


# --- loading


def test_load_directory(ss_raw):
    assert len(ss_raw) == N_SAMPLES
    assert ss_raw.launch_time == sorted(ss_raw.launch_time)
    assert ss_raw.sonde_no[0] == "1101771"


def test_load_single_file(sample_file):
    ss = Sondeset(sample_file)
    assert len(ss) == 1
    assert str(ss) == 'N=1, sonde_no=["1101771"]'


def test_load_list_and_str(sample_files):
    assert len(Sondeset(sample_files[:3])) == 3
    assert len(Sondeset([str(f) for f in sample_files[:2]])) == 2
    assert len(Sondeset(str(sample_files[0]))) == 1


def test_duplicated_inputs_are_loaded_once(sample_dir, sample_file):
    ss = Sondeset([sample_file, sample_dir, sample_file])
    assert len(ss) == N_SAMPLES
    assert len(set(ss.sonde_no)) == N_SAMPLES


def test_missing_path(tmp_path):
    with pytest.raises(FileNotFoundError):
        Sondeset(tmp_path / "not_exist.CSV")


def test_lowercase_extension(sample_file, tmp_path):
    (tmp_path / sample_file.name.replace(".CSV", ".csv")).write_bytes(sample_file.read_bytes())
    (tmp_path / "F2024061806S1101771.txt").write_text("not a sonde file")
    ss = Sondeset(tmp_path)
    assert ss.sonde_no == ["1101771"]


def test_empty_directory(tmp_path):
    with pytest.raises(FileNotFoundError, match="No sonde data files"):
        Sondeset(tmp_path, interp="z")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"interp": "x"},
        {"interp": "Z"},
        {"interp": "z", "interp_dz": 0},
        {"interp": "p", "interp_pmin": 1100, "interp_pmax": 50},
    ],
)
def test_invalid_interp_args(sample_file, kwargs):
    with pytest.raises(ValueError):
        Sondeset(sample_file, **kwargs)


def test_file_without_valid_records(sample_dir, sample_file, tmp_path):
    # keep only the header lines (6 lines + column names)
    lines = sample_file.read_text().splitlines()
    lines[0] = lines[0].replace(",1101771,", ",9999999,")
    empty = tmp_path / "F2024061900S9999999.CSV"
    empty.write_text("\n".join(lines[:7]) + "\n")

    with pytest.warns(UserWarning, match="No valid records"):
        s = Sonde(empty, interp="z")
    assert s.df["Prs"].isna().all()

    files = sorted(sample_dir.glob("F*S*.CSV"))[:2] + [empty]
    with pytest.warns(UserWarning, match="No valid records"):
        ss = Sondeset(files, interp="z")
    assert ss.ds.sizes["n"] == 3


# --- indexing


def test_getitem(ss_raw):
    assert ss_raw[0].sonde_no == "1101771"
    assert ss_raw[np.int64(1)].sonde_no == ss_raw.sonde_no[1]
    assert ss_raw[-1].sonde_no == ss_raw.sonde_no[-1]
    assert ss_raw["1101323"].sonde_no == "1101323"
    assert [s.sonde_no for s in ss_raw[1:3]] == ss_raw.sonde_no[1:3]
    assert [s.sonde_no for s in ss_raw] == ss_raw.sonde_no


def test_getitem_errors(ss_raw):
    with pytest.raises(KeyError, match="not found"):
        ss_raw["0000000"]
    with pytest.raises(IndexError):
        ss_raw[100]
    with pytest.raises(TypeError):
        ss_raw[1.0]


# --- interpolated dataset


def test_ds_requires_interp(ss_raw):
    with pytest.raises(ValueError, match="interp"):
        ss_raw.ds


def test_ds_single_profile(sample_file):
    ds = Sondeset(sample_file, interp="z").ds
    assert ds.sizes["n"] == 1


def test_ds_z(ss_z):
    ds = ss_z.ds
    assert dict(ds.sizes) == {"n": N_SAMPLES, "z": 2001}
    assert set(ds.data_vars) == {"p", "tmp", "wd", "ws", "rh", "launch_time", "time"}
    assert pd.Index(ds["z"].values).is_monotonic_increasing
    assert np.isnan(ds["p"].values[0, 0])
    # time is NaT where the profile is out of the observed range
    assert np.isnat(ds["time"].values[0, 0])
    assert not (np.isnat(ds["time"].values) & ~np.isnan(ds["tmp"].values)).any()


def test_ds_p(ss_p):
    ds = ss_p.ds
    assert dict(ds.sizes) == {"n": N_SAMPLES, "p": 1051}
    assert set(ds.data_vars) == {"z", "tmp", "wd", "ws", "rh", "launch_time", "time"}
    assert pd.Index(ds["p"].values).is_monotonic_decreasing
    assert np.isnan(ds["p"].values).sum() == 0


# --- representation


def test_str_with_interp(ss_z):
    assert str(ss_z).splitlines()[1] == "interp z: zmin=0.0, zmax=20000.0, dz=10.0"
    assert "<br>" in ss_z._repr_html_()
