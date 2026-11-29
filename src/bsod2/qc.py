#! /usr/bin/env python3

from datetime import datetime
import numpy as np
import pandas as pd
import warnings


def _parse_hex(value) -> float:
    """parse a hexadecimal string (e.g. "000c") into a number. return NaN if invalid."""

    try:
        return float(int(str(value).strip(), 16))
    except ValueError:
        return np.nan

remove_columns = [
    "ST",
    "SondeN",
    "FCnt",
    "AGC",
    "rcvFREQ",
    "GF",
    "FE",
    "V",
    "RE",
    "N1",
    "N2",
    "N3",
    "N4",
    "N5",
    "N6",
    "N7",
    "N8",
    "Press0",
    "Temp0",
    "Humi0",
]
cast_fields = [
    "WD",
    "WS",
    "Height",
    "Xdistanc",
    "Ydistanc",
    "GeodetLat",
    "GeodetLon",
    "Prs",
    "Tmp",
    "Hum",
]


def numeric_condition_idx(df: pd.DataFrame, field: str, conditions: list) -> pd.Series:
    """evaluate whether the field matches any of the given values (OR conditions)

    Parameters
    ----------
    df : pd.DataFrame
        target DataFrame
    field : str
        target field name
    conditions : list
        accepted numerical values

    Returns
    -------
    pd.Series
        boolean Series, True where the field equals one of ``conditions``
    """

    return pd.to_numeric(df[field], errors="coerce").isin(conditions)


def get_qc_df(
    raw_df: pd.DataFrame,
    sonde_no: str,
    launch_time: datetime,
    **kwargs,
) -> pd.DataFrame:
    """get post QC DataFrame

    Parameters
    ----------
    raw_df : pd.DataFrame
        raw DataFrame
    sonde_no : str
        sonde No.
    launch_time : datetime
        launch time

    Returns
    -------
    pd.DataFrame
        post QC DataFrame
    """

    df = raw_df.copy()

    # --- rename column name.
    df.columns = [c.replace(" ", "") for c in df.columns]

    # --- remove error records.
    # observation status(ST)
    st = numeric_condition_idx(df, "ST", [7])
    # reciever error status(RE)
    re = numeric_condition_idx(df, "RE", [0, 4])
    # sonde No.(sondeN)
    sonden = df["SondeN"].astype(str).str.strip() == sonde_no
    # GPS Flag(GF)
    gf = numeric_condition_idx(df, "GF", [4, 3, 2, 1])
    # number of the GPS satellite(N)
    n = pd.to_numeric(df["N"], errors="coerce") >= 4

    condition = st & re & sonden & gf & n
    df = df[condition].copy()
    df = df.reset_index(drop=True)

    # ---- time control
    time_cname = df.columns[0]

    df = df.rename(columns={time_cname: "Time"})

    if len(df) == 0:
        warnings.warn(f"No valid records found for sonde {sonde_no}.")
    else:
        # the records only have the time of day ("HH:MM:SS").
        # the date of the first record is chosen so that it is the closest to
        # the launch time (the launch date, or the day before/after it when
        # midnight lies between them), and one day is added each time the time
        # of day goes back (i.e. midnight is crossed).
        time_of_day = pd.to_timedelta(
            pd.to_datetime(df["Time"], format="%H:%M:%S", errors="coerce")
            - pd.Timestamp("1900-01-01")
        )
        # Compare successive valid times while leaving invalid records as NaT.
        day_offset = (time_of_day.ffill().diff() < pd.Timedelta(0)).cumsum()
        launch_time = pd.Timestamp(launch_time)
        first_tod = time_of_day.dropna()
        first_date = launch_time.normalize()
        if len(first_tod) > 0:
            candidates = [
                first_date + pd.Timedelta(days=d) + first_tod.iloc[0] for d in (-1, 0, 1)
            ]
            best = min(candidates, key=lambda t: abs(t - launch_time))
            first_date = best.normalize()
        df["Time"] = (
            first_date + time_of_day + pd.to_timedelta(day_offset, unit="D")
        ).astype("datetime64[ns]")

    if len(df) > 0:

        # --- error control
        prs = pd.to_numeric(df["Press0"], errors="coerce").values.copy()
        tmp = pd.to_numeric(df["Temp0"], errors="coerce").values.copy()
        hum = pd.to_numeric(df["Humi0"], errors="coerce").values.copy()

        # VE: meteorological error status (OR of the following, 0-7)
        #   1: pressure error, 2: temperature error, 4: humidity error
        # records whose VE cannot be read or is out of range are treated as invalid.
        ve = pd.to_numeric(df["V"], errors="coerce").to_numpy(dtype=float)
        ve_invalid = np.isnan(ve) | (ve < 0) | (ve > 7)
        ve_int = np.where(ve_invalid, 0, ve).astype(np.int64)
        prs[ve_invalid | ((ve_int & 0x1) != 0)] = np.nan
        tmp[ve_invalid | ((ve_int & 0x2) != 0)] = np.nan
        hum[ve_invalid | ((ve_int & 0x4) != 0)] = np.nan

        # FE: frequency error status (OR of the following, 4-digit hexadecimal)
        #   1000: reference, 2000: internal temperature,
        #   4000: voltage high reference, 8000: voltage low reference
        #         -> pressure, temperature and humidity are all invalid.
        #   0100 / 0200 / 0400: temperature / humidity / pressure (even frame)
        #   0010 / 0020 / 0040: temperature / humidity / pressure (odd frame)
        #   0001 - 0008: spare elements (not used)
        # records whose FE or FCnt cannot be read are treated as invalid.
        fe = df["FE"].map(_parse_hex).to_numpy(dtype=float)
        fcnt = pd.to_numeric(df["FCnt"], errors="coerce").to_numpy(dtype=float)
        fe_invalid = np.isnan(fe) | np.isnan(fcnt)
        fe_int = np.where(fe_invalid, 0, fe).astype(np.int64)
        even = np.where(fe_invalid, 0, fcnt).astype(np.int64) % 2 == 0

        ref_error = fe_invalid | ((fe_int & 0xF000) != 0)

        def fe_error(even_bit: int, odd_bit: int) -> np.ndarray:
            bit = np.where(even, even_bit, odd_bit)
            return ref_error | ((fe_int & bit) != 0)

        tmp[fe_error(0x0100, 0x0010)] = np.nan
        hum[fe_error(0x0200, 0x0020)] = np.nan
        prs[fe_error(0x0400, 0x0040)] = np.nan

        df["Prs"] = prs
        df["Tmp"] = tmp
        df["Hum"] = hum
    else:
        df["Prs"] = np.nan
        df["Tmp"] = np.nan
        df["Hum"] = np.nan

    df = df.drop(columns=[c for c in remove_columns if c in df.columns])
    df = df.reset_index(drop=True)

    # --- cast some fields
    for field in cast_fields:
        if field in df.columns:
            df[field] = pd.to_numeric(df[field], errors="coerce")
        else:
            df[field] = np.nan

    df["Time"] = pd.to_datetime(df["Time"], errors="coerce").astype("datetime64[ns]")

    return df


def interp_df(
    df: pd.DataFrame, field: str, min: float, max: float, step: float, **kwargs
) -> pd.DataFrame:
    """interpolate with vertical coordinate(z or p).

    Parameters
    ----------
    df : pd.DataFrame
        target DataFrame
    field : str
        intepolate axis name.(""p" or "z")
    min : float
        minimum value of interpolated axis.
    max : float
        maximum value of interpolated axis.
    step : float
        step value of interpolated axis.

    Returns
    -------
    pd.DataFrame
        interpolated DataFrame

    Raises
    ------
    ValueError
        raise if field is not "z" or "p"
    """

    if field not in ["z", "p"]:
        raise ValueError("field must be either 'z' or 'p'.")

    col_name = "Height" if field == "z" else "Prs"
    df = df.sort_values(col_name).reset_index(drop=True)
    # build the axis from the number of steps to avoid floating point overshoot
    # beyond max (e.g. np.arange(0, 0.3 + 0.1, 0.1) has 0.4).
    n_steps = int(np.floor((max - min) / step + 1e-9))
    end = min + n_steps * step
    if np.isclose(end, max):
        end = max
    new_col = np.linspace(min, end, n_steps + 1)
    df_interp = pd.DataFrame({col_name: new_col})
    for field in ["Time", *cast_fields]:

        if field == col_name:
            continue
        elif field == "Time":
            mask = df[col_name].notna() & df["Time"].notna()
            if np.sum(mask) < 3:
                df_interp["Time"] = np.full(
                    new_col.shape[0], np.datetime64("NaT", "ns")
                )
            else:
                x = df.loc[mask, col_name].to_numpy(dtype=float)
                t = df.loc[mask, "Time"].astype("datetime64[ns]").astype("int64")
                t = t.to_numpy(dtype=float)

                # values outside the original data range are filled with NaT.
                t_interp = np.interp(new_col, x, t, left=np.nan, right=np.nan)
                time_interp = np.full(new_col.shape[0], np.datetime64("NaT", "ns"))
                valid = ~np.isnan(t_interp)
                time_interp[valid] = t_interp[valid].astype("int64").astype(
                    "datetime64[ns]"
                )
                df_interp["Time"] = time_interp
        else:
            x = df[col_name].to_numpy(dtype=float)
            y = df[field].to_numpy(dtype=float)
            mask = ~np.isnan(x) & ~np.isnan(y)

            if np.sum(mask) < 3:
                df_interp[field] = np.full((new_col.shape[0],), np.nan)
            else:
                values = y[mask]
                if field == "WD":
                    # Interpolate across north along the shorter angular path.
                    values = np.rad2deg(np.unwrap(np.deg2rad(values)))
                interpolated = np.interp(
                    new_col,
                    x[mask],
                    values,
                    left=np.nan,
                    right=np.nan,
                )
                df_interp[field] = (
                    interpolated % 360 if field == "WD" else interpolated
                )

    return df_interp
