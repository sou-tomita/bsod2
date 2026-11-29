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


@pytest.mark.parametrize("fe_column", ["FE", "  FE"])
def test_blank_fe_does_not_invalidate_other_records(write_raw_sonde, fe_column):
    path = write_raw_sonde([{}, {"FE": ""}, {"FE": "0100"}, {}])
    # Both padded and unpadded headers occur in raw files.
    path.write_text(path.read_text().replace(",FE,", f",{fe_column},"))
    df = Sonde(path).df
    assert len(df) == 4
    assert df.loc[[0, 3], ["Prs", "Tmp", "Hum"]].notna().all().all()
    assert df.loc[1, ["Prs", "Tmp", "Hum"]].isna().all()
    assert pd.isna(df.loc[2, "Tmp"])
    assert df.loc[2, ["Prs", "Hum"]].notna().all()
    assert pd.api.types.is_numeric_dtype(df["DCnt"])


@pytest.mark.parametrize("sonde_no", ["1101771", "0101771"])
def test_blank_sonde_number_does_not_remove_other_records(write_raw_sonde, sonde_no):
    path = write_raw_sonde(
        [{"SondeN": f" {sonde_no} "}, {"SondeN": ""}, {}], sonde_no=sonde_no
    )
    df = Sonde(path).df
    assert len(df) == 2
    assert df[["Prs", "Tmp", "Hum"]].notna().all().all()


@pytest.mark.parametrize("pressure_errors", [["1"] * 5, ["1", "0", "0", "0", "1"]])
def test_save_and_html_keep_height_profiles_without_pressure(
    write_raw_sonde, tmp_path, pressure_errors
):
    path = write_raw_sonde([{"V": v} for v in pressure_errors])
    s = Sonde(path, interp="z", interp_zmin=90, interp_zmax=150, interp_dz=5)
    before = s.df.copy()
    s.save_df(tmp_path / "qc.csv")
    saved = pd.read_csv(tmp_path / "qc.csv")
    np.testing.assert_array_equal(saved["Height"], np.arange(100, 141, 5))
    np.testing.assert_allclose(saved["Tmp"], 20)
    np.testing.assert_allclose(saved["Hum"], 50)
    assert saved["Prs"].isna().any()
    if "0" in pressure_errors:
        assert saved.loc[saved["Height"].between(110, 130), "Prs"].notna().all()
    else:
        assert saved["Prs"].isna().all()
    assert "20.00" in s._repr_html_()
    pd.testing.assert_frame_equal(s.df, before)
