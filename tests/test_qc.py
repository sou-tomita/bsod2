from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from bsod2.qc import get_qc_df, interp_df

SONDE_NO = "1101771"
LAUNCH_TIME = datetime(2024, 6, 18, 23, 59, 58)

RAW_COLUMNS = [
    "Time(LT UTC+09.0)", "DCnt", "ST", "RE", "SondeN", " FCnt", "AGC", "rcvFREQ",
    "WM", "WD", "WS", "Height", "Xdistanc", "Ydistanc", "GF", "HDP", "PDP",
    "GeodetLat", "GeodetLon", "V", "Press0", "Temp0", "Humi0", "  FE",
    "FRT", "FTI", "FVH", "FVL", "FSP1", "FSP2", "FSP3", "FSP4",
    "N", "N1", "N2", "N3", "N4", "N5", "N6", "N7", "N8",
]  # fmt: skip


def make_raw(records: list[dict]) -> pd.DataFrame:
    """raw DataFrame of valid records; each dict overrides some fields."""

    rows = []
    for i, rec in enumerate(records):
        row = dict.fromkeys(RAW_COLUMNS, "0")
        row.update(
            {
                "Time(LT UTC+09.0)": f"23:59:{58 + i:02d}" if i < 2 else f"00:00:{i - 2:02d}",
                "ST": "7",
                "RE": "0",
                "SondeN": SONDE_NO,
                " FCnt": f"{2 * i:05d}",
                "GF": "4",
                "N": "8",
                "V": "0",
                "Press0": "1000.0",
                "Temp0": "20.0",
                "Humi0": "50.0",
                "  FE": "0000",
                "Height": f"{10.0 * i}",
            }
        )
        for k, v in rec.items():
            row[{"FE": "  FE", "FCnt": " FCnt", "Time": "Time(LT UTC+09.0)"}.get(k, k)] = v
        rows.append(row)
    return pd.DataFrame(rows, columns=RAW_COLUMNS)


def nan_fields(row: pd.Series) -> list[str]:
    return [c for c in ["Prs", "Tmp", "Hum"] if np.isnan(row[c])]


@pytest.mark.parametrize(
    ("fe", "fcnt", "expected"),
    [
        ("0000", 0, []),
        # even frame
        ("0100", 0, ["Tmp"]),
        ("0200", 0, ["Hum"]),
        ("0400", 0, ["Prs"]),
        ("0500", 0, ["Prs", "Tmp"]),
        ("0010", 0, []),
        # odd frame
        ("0010", 1, ["Tmp"]),
        ("0020", 1, ["Hum"]),
        ("0040", 1, ["Prs"]),
        ("0100", 1, []),
        # lower-case hexadecimal (0x0800 / 0x0080 are undefined)
        ("0e00", 0, ["Prs", "Hum"]),
        ("00e0", 1, ["Prs", "Hum"]),
        # spare elements are ignored
        ("000f", 0, []),
        # reference frequency errors invalidate all
        ("1000", 0, ["Prs", "Tmp", "Hum"]),
        ("2000", 1, ["Prs", "Tmp", "Hum"]),
        ("4000", 0, ["Prs", "Tmp", "Hum"]),
        ("c000", 0, ["Prs", "Tmp", "Hum"]),
        # unreadable FE
        ("----", 0, ["Prs", "Tmp", "Hum"]),
    ],
)
def test_fe_flags(fe, fcnt, expected):
    df = get_qc_df(make_raw([{"FE": fe, "FCnt": f"{fcnt:05d}"}]), SONDE_NO, LAUNCH_TIME)
    assert nan_fields(df.iloc[0]) == expected


@pytest.mark.parametrize(
    ("ve", "expected"),
    [
        ("0", []),
        ("1", ["Prs"]),
        ("2", ["Tmp"]),
        ("4", ["Hum"]),
        ("6", ["Tmp", "Hum"]),
        ("7", ["Prs", "Tmp", "Hum"]),
        ("8", ["Prs", "Tmp", "Hum"]),
        ("-", ["Prs", "Tmp", "Hum"]),
    ],
)
def test_ve_flags(ve, expected):
    df = get_qc_df(make_raw([{"V": ve}]), SONDE_NO, LAUNCH_TIME)
    assert nan_fields(df.iloc[0]) == expected


def test_invalid_records_are_removed():
    raw = make_raw(
        [
            {},
            {"ST": "6"},  # before launch
            {"RE": "1"},  # demodulation error
            {"RE": "4"},  # accepted
            {"SondeN": "-------"},
            {"GF": "0"},
            {"N": "3"},
        ]
    )
    df = get_qc_df(raw, SONDE_NO, LAUNCH_TIME)
    assert len(df) == 2


def test_time_crosses_midnight():
    df = get_qc_df(make_raw([{}] * 4), SONDE_NO, LAUNCH_TIME)
    assert df["Time"].dtype == "datetime64[ns]"
    assert list(df["Time"]) == [
        pd.Timestamp("2024-06-18 23:59:58"),
        pd.Timestamp("2024-06-18 23:59:59"),
        pd.Timestamp("2024-06-19 00:00:00"),
        pd.Timestamp("2024-06-19 00:00:01"),
    ]


def test_first_record_after_midnight():
    # launched at 23:59:58, the first valid record is after midnight
    raw = make_raw([{"Time": "00:00:01"}, {"Time": "00:00:02"}])
    df = get_qc_df(raw, SONDE_NO, LAUNCH_TIME)
    assert df["Time"].iloc[0] == pd.Timestamp("2024-06-19 00:00:01")


def test_first_record_before_midnight_with_launch_after_midnight():
    raw = make_raw([{"Time": "23:59:59"}, {"Time": "00:00:00"}])
    df = get_qc_df(raw, SONDE_NO, datetime(2024, 6, 19, 0, 0, 1))
    assert list(df["Time"]) == [
        pd.Timestamp("2024-06-18 23:59:59"),
        pd.Timestamp("2024-06-19 00:00:00"),
    ]


@pytest.mark.parametrize("invalid", ["", "invalid"])
def test_midnight_with_invalid_times(invalid):
    raw = make_raw([
        {"Time": invalid}, {"Time": "23:59:59"}, {"Time": invalid},
        {"Time": "00:00:01"}, {"Time": "23:59:59"}, {"Time": invalid},
        {"Time": "00:00:02"},
    ])
    times = get_qc_df(raw, SONDE_NO, LAUNCH_TIME)["Time"]
    assert times.iloc[[0, 2, 5]].isna().all()
    assert times.dropna().tolist() == [
        pd.Timestamp("2024-06-18 23:59:59"),
        pd.Timestamp("2024-06-19 00:00:01"),
        pd.Timestamp("2024-06-19 23:59:59"),
        pd.Timestamp("2024-06-20 00:00:02"),
    ]


def test_no_valid_records():
    with pytest.warns(UserWarning, match="No valid records"):
        df = get_qc_df(make_raw([{"ST": "6"}]), SONDE_NO, LAUNCH_TIME)
    assert len(df) == 0
    for col in ["Time", "Prs", "Tmp", "Hum", "Height", "WD", "WS"]:
        assert col in df.columns
    assert "FE" not in df.columns


def test_interp_fills_outside_range_with_nan():
    df = pd.DataFrame(
        {
            "Time": pd.date_range("2024-06-18 06:00:00", periods=5, freq="s"),
            "Height": [100.0, 110.0, 120.0, 130.0, 140.0],
            "Prs": [1000.0, 999.0, 998.0, 997.0, 996.0],
            **{c: np.arange(5.0) for c in ["WD", "WS", "Xdistanc", "Ydistanc", "GeodetLat", "GeodetLon", "Tmp", "Hum"]},
        }
    )  # fmt: skip
    out = interp_df(df, "z", 90.0, 150.0, 5.0)

    inside = (out["Height"] >= 100) & (out["Height"] <= 140)
    assert out.loc[inside, "Prs"].notna().all()
    assert out.loc[~inside, "Prs"].isna().all()
    assert out.loc[inside, "Time"].notna().all()
    assert out.loc[~inside, "Time"].isna().all()
    assert out.loc[out["Height"] == 105, "Time"].iloc[0] == pd.Timestamp("2024-06-18 06:00:00.5")


@pytest.mark.parametrize(
    ("vmin", "vmax", "step", "expected"),
    [
        (0.0, 0.3, 0.1, [0.0, 0.1, 0.2, 0.3]),
        (0.0, 105.0, 10.0, [10.0 * i for i in range(11)]),
        (50.0, 1100.0, 1.0, list(np.arange(50.0, 1101.0))),
    ],
)
def test_interp_axis(vmin, vmax, step, expected):
    df = pd.DataFrame(
        {"Time": pd.to_datetime([]), "Height": [], **{c: [] for c in ["Prs", "WD", "WS", "Xdistanc", "Ydistanc", "GeodetLat", "GeodetLon", "Tmp", "Hum"]}}
    )  # fmt: skip
    out = interp_df(df, "z", vmin, vmax, step)
    np.testing.assert_allclose(out["Height"].to_numpy(), expected)
    assert out["Height"].max() <= vmax


def test_interp_rejects_unknown_axis():
    with pytest.raises(ValueError):
        interp_df(pd.DataFrame(), "x", 0, 1, 1)


@pytest.mark.parametrize("axis", ["z", "p"])
@pytest.mark.parametrize("directions", [[350., 10., 20.], [10., 350., 340.]])
def test_interp_wind_direction_across_north(axis, directions):
    from bsod2.qc import cast_fields

    df = pd.DataFrame({c: [1., 2., 3.] for c in cast_fields})
    df["Time"] = pd.date_range("2024-06-18", periods=3, freq="s")
    df["Height"] = [100., 200., 300.]
    df["Prs"] = [900., 1000., 1100.]
    df["WD"] = directions
    df["WS"] = [10., 20., 30.]
    col = "Height" if axis == "z" else "Prs"
    start = df[col].iloc[0]
    out = interp_df(df, axis, start - 50, start + 250, 50)
    mid = out.loc[out[col] == start + 50].iloc[0]
    assert (mid["WD"] + 180) % 360 - 180 == pytest.approx(0)
    assert mid["WS"] == pytest.approx(15)
    np.testing.assert_allclose(out.loc[out[col].isin(df[col]), "WD"], directions)
    assert out.iloc[[0, -1]][["WD", "WS"]].isna().all().all()
    assert out["WD"].dropna().between(0, 360, inclusive="left").all()
