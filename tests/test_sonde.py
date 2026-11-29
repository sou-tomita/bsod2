import warnings

import numpy as np
import pandas as pd
import pytest

from bsod2.sonde import Sonde


@pytest.fixture(scope="module")
def sonde(sample_file):
    return Sonde(sample_file)


@pytest.fixture(scope="module")
def sonde_z(sample_file):
    return Sonde(sample_file, interp="z")


def test_header(sonde):
    assert sonde.sonde_no == "1101771"
    assert sonde.launch_time == pd.Timestamp("2024-06-18 06:01:42")
    assert sonde.product_name.strip() == "iMS-100"
    assert str(sonde).startswith("Sonde(sonde_no=1101771")


def test_qc_df(sonde):
    df = sonde.df
    assert len(df) == 4174
    assert df["Time"].dtype == "datetime64[ns]"
    assert df["Time"].iloc[0] == pd.Timestamp("2024-06-18 06:01:42")
    assert df["Time"].is_monotonic_increasing
    for col in ["FE", "V", "Press0", "ST"]:
        assert col not in df.columns


def test_accessors_have_units(sonde):
    assert str(sonde.p.units) == "hectopascal"
    assert str(sonde.t.units) == "degree_Celsius"
    assert str(sonde.u.units) == "meter / second"
    assert sonde.td.shape == sonde.t.shape


def test_rm_descending(sample_file):
    s = Sonde(sample_file, rm_descending=True)
    assert (s.df["Height"].diff().dropna() >= 0).all()


def test_save_df(sonde, sonde_z, tmp_path):
    sonde.save_df(tmp_path / "a.csv")
    assert len(pd.read_csv(tmp_path / "a.csv")) == len(sonde.df)

    sonde_z.save_df(tmp_path / "z.csv")
    sonde_z.save_df(tmp_path / "z_all.csv", dropna=False)
    saved = pd.read_csv(tmp_path / "z.csv")
    assert saved["Prs"].notna().all()
    assert len(pd.read_csv(tmp_path / "z_all.csv")) == len(sonde_z.df) == 2001
    assert len(saved) < 2001


def test_repr_html_does_not_change_df(sonde):
    before = sonde.df["Time"].copy()
    assert "1101771" in sonde._repr_html_()
    assert sonde.df["Time"].dtype == "datetime64[ns]"
    pd.testing.assert_series_equal(sonde.df["Time"], before)


def test_dewpoint_is_nan_for_zero_humidity(sonde):
    rh = sonde.df["Hum"].to_numpy()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        td = sonde.td.m
    assert not np.isinf(td).any()
    assert np.isnan(td[rh <= 0]).all()
    assert np.isfinite(td[rh > 0]).all()


@pytest.mark.parametrize("interp", [None, "z", "p"])
def test_plot_emagram(sample_file, tmp_path, interp):
    s = Sonde(sample_file, interp=interp)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        s.plot_emagram(tmp_path)
    assert (tmp_path / "1101771.png").stat().st_size > 0
