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
    assert sonde.product_name == "iMS-100"
    assert str(sonde).startswith("Sonde(sonde_no=1101771")
    assert "product_name=iMS-100," in str(sonde)


def test_top_level_import():
    import bsod2

    assert bsod2.Sonde is Sonde
    assert bsod2.__version__ == "1.1.0"


@pytest.mark.parametrize(("interp", "col", "first"), [("p", "Prs", 1100.0), ("z", "Height", 0.0)])
def test_interp_index_is_reset(sample_file, interp, col, first):
    df = Sonde(sample_file, interp=interp).df
    assert list(df.index) == list(range(len(df)))
    assert df.loc[0, col] == first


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


def test_repr_html_does_not_change_df(sonde, sonde_z):
    for s in [sonde, sonde_z]:
        before = s.df.copy()
        html = s._repr_html_()
        assert "1101771" in html
        assert html.count("<tbody>") == 1 and html.split("<tbody>")[1].count("<tr>") == 5
        pd.testing.assert_frame_equal(s.df, before)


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


def test_plot_emagram_accepts_str(sonde, tmp_path):
    sonde.plot_emagram(str(tmp_path / "fig"))
    assert (tmp_path / "fig" / "1101771.png").exists()
