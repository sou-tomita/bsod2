#! /usr/bin/env python3

from dataclasses import dataclass, field
from datetime import datetime
import io
import metpy.calc as mpcalc
import numpy as np
from metpy.units import units
from pathlib import Path
import pandas as pd
import pint
from textwrap import dedent

from .qc import cast_fields, get_qc_df, interp_df
from .plot import plot_tmp_emagram


INTERP_AXES = ("p", "z")


def validate_interp_args(
    interp: str | None,
    pmin: float,
    pmax: float,
    dp: float,
    zmin: float,
    zmax: float,
    dz: float,
) -> None:
    """check the interpolation arguments

    Raises
    ------
    ValueError
        if ``interp`` is not None, "p" or "z", or the selected axis is invalid
    """

    if interp is None:
        return
    if interp not in INTERP_AXES:
        raise ValueError(f"interp must be None, 'p' or 'z', got {interp!r}.")

    vmin, vmax, step = (pmin, pmax, dp) if interp == "p" else (zmin, zmax, dz)
    if step <= 0:
        raise ValueError(f"step of the interpolated {interp} axis must be positive.")
    if vmin >= vmax:
        raise ValueError(
            f"minimum of the interpolated {interp} axis must be smaller than the maximum."
        )


@dataclass(frozen=True)
class Sonde:
    """
    Single radiosonde profile.

    Read one raw sonde file and apply quality control.

    Parameters
    ----------
    fpath : str | Path
        path of raw file
    rm_descending : bool, optional
        True to remove descending records, by default False
    interp : str | None, optional
        name of interpolation axis. if None, interpolation is not performed, by default None
    interp_pmin : float, optional
        minimum value of interpolated pressure axis, by default 50.0
    interp_pmax : float, optional
        maximum value of interpolated pressure axis, by default 1100.0
    interp_dp : float, optional
        step value of interpolated pressure axis, by default 1.0
    interp_zmin : float, optional
        minimum value of interpolated z axis, by default 0.0
    interp_zmax : float, optional
        maximum value of interpolated z axis, by default 20000.0
    interp_dz : float, optional
        step value of interpolated z axis, by default 10.0

    """

    fpath: str | Path
    rm_descending: bool = False
    interp: str | None = None
    interp_pmin: float = 50.0
    interp_pmax: float = 1100.0
    interp_dp: float = 1.0
    interp_zmin: float = 0.0
    interp_zmax: float = 20000.0
    interp_dz: float = 10.0
    sonde_no: str = field(init=False, repr=False)
    launch_time: datetime = field(init=False, repr=False)
    product_name: str = field(init=False, repr=False)
    df: pd.DataFrame = field(init=False, repr=False)

    def __post_init__(self) -> None:

        validate_interp_args(
            self.interp,
            self.interp_pmin,
            self.interp_pmax,
            self.interp_dp,
            self.interp_zmin,
            self.interp_zmax,
            self.interp_dz,
        )

        with open(self.fpath, "r") as f:
            raw_data = f.read()

        # parse the header lines
        head_lines = raw_data.splitlines()[:6]
        line1 = [v.strip() for v in head_lines[0].split(",")]
        product_name = line1[0]
        __sonde_no = line1[1]
        __launch_time = datetime.strptime(f"{line1[4]} {line1[5]}", "%Y/%m/%d %H:%M:%S")

        object.__setattr__(self, "sonde_no", __sonde_no)
        object.__setattr__(self, "launch_time", __launch_time)
        object.__setattr__(self, "product_name", product_name)

        df = self.__get_df(raw_data)

        object.__setattr__(self, "df", df)

    def __get_df(self, raw_data: str | None = None) -> pd.DataFrame:

        if raw_data is None:
            with open(self.fpath, "r") as f:
                raw_data = f.read()

        # add column name "V" if it is not included in the raw data.
        if ",V,Press0," not in raw_data:
            raw_data = raw_data.replace(",,,Press0,", ",V,Press0,")

        # Preserve identifiers and hexadecimal flags even when other records
        # contain blanks. Header spacing varies between raw files.
        columns = pd.read_csv(io.StringIO(raw_data), skiprows=6, nrows=0).columns
        string_fields = {
            c: str for c in columns if c.replace(" ", "") in {"SondeN", "FE"}
        }
        df = pd.read_csv(
            io.StringIO(raw_data), skiprows=6, low_memory=False, dtype=string_fields
        )

        # conduct QC. (a file without records gives an empty DataFrame with
        # the same columns, so that it can be combined with the others.)
        df = get_qc_df(df, self.sonde_no, self.launch_time)

        # remove records with descending height.
        if self.rm_descending or (self.interp is not None):
            df = df[df["Height"].cummax() == df["Height"]].reset_index(drop=True)

        # interpolate the data if specified.
        if self.interp == "p":
            df = interp_df(df, "p", self.interp_pmin, self.interp_pmax, self.interp_dp)
            df = df.sort_values("Prs", ascending=False).reset_index(drop=True)
        elif self.interp == "z":
            df = interp_df(df, "z", self.interp_zmin, self.interp_zmax, self.interp_dz)
            df = df.sort_values("Height").reset_index(drop=True)

        return df

    @property
    def time(self) -> pd.Series:
        """time

        Returns
        -------
        pd.Series
            time series
        """

        return self.df["Time"]

    @property
    def lat(self) -> pint.Quantity:
        """latitude

        Returns
        -------
        pint.Quantity
            latitude with units("degrees")
        """

        return self.df["GeodetLat"].values * units.degrees

    @property
    def lon(self) -> pint.Quantity:
        """longitude

        Returns
        -------
        pint.Quantity
            longitude with units ("degrees")
        """

        return self.df["GeodetLon"].values * units.degrees

    @property
    def x(self) -> pint.Quantity:
        """x-displacement from the launch point

        Returns
        -------
        pint.Quantity
            x-displacement with units("m")
        """

        return self.df["Xdistanc"].values * units.meters

    @property
    def y(self) -> pint.Quantity:
        """y-displacement from the launch point

        Returns
        -------
        pint.Quantity
            y-displacement with units("m")
        """

        return self.df["Ydistanc"].values * units.meters

    @property
    def p(self) -> pint.Quantity:
        """pressure

        Returns
        -------
        pint.Quantity
            pressure with units("hPa")
        """

        return self.df["Prs"].values * units.hPa

    @property
    def z(self) -> pint.Quantity:
        """height

        Returns
        -------
        pint.Quantity
            height with units("m")
        """

        return self.df["Height"].values * units.m

    @property
    def t(self) -> pint.Quantity:
        """temperature

        Returns
        -------
        pint.Quantity
            temperature with units("degC")
        """

        return self.df["Tmp"].values * units.degC

    @property
    def rh(self) -> pint.Quantity:
        """relative humidity

        Returns
        -------
        pint.Quantity
            relative humidity with units("percent")
        """

        return self.df["Hum"].values * units.percent

    @property
    def wd(self) -> pint.Quantity:
        """wind direction

        Returns
        -------
        pint.Quantity
            wind direction with units("degrees")
        """

        return self.df["WD"].values * units.degrees

    @property
    def ws(self) -> pint.Quantity:
        """wind speed

        Returns
        -------
        pint.Quantity
            wind speed with units("m/s")
        """

        return self.df["WS"].values * units.meter / units.second

    @property
    def u(self) -> pint.Quantity:
        """u component of wind

        Returns
        -------
        pint.Quantity
            u component of wind with units("m/s")
        """

        u, _ = mpcalc.wind_components(self.ws, self.wd)

        return u.to("m/s")

    @property
    def v(self) -> pint.Quantity:
        """v component of wind

        Returns
        -------
        pint.Quantity
            v component of wind with units("m/s")
        """

        _, v = mpcalc.wind_components(self.ws, self.wd)

        return v.to("m/s")

    @property
    def td(self) -> pint.Quantity:
        """dew point temperature

        Returns
        -------
        pint.Quantity
            dew point temperature with units("degC")
        """

        # dew point is undefined for non-positive relative humidity.
        rh = self.rh
        rh = np.where(rh.m > 0, rh.m, np.nan) * rh.units
        with np.errstate(divide="ignore", invalid="ignore"):
            td = mpcalc.dewpoint_from_relative_humidity(self.t, rh)
        return td.to("degC")

    def __len__(self) -> int:

        return len(self.df)

    def _observed_df(self) -> pd.DataFrame:
        """Keep records with observed values, excluding the interpolation axis."""

        axis_col = {"p": "Prs", "z": "Height"}.get(self.interp)
        value_cols = [
            c for c in cast_fields if c in self.df.columns and c != axis_col
        ]
        return self.df.dropna(subset=value_cols, how="all") if value_cols else self.df

    def save_df(self, fpath: str | Path, dropna: bool = True) -> None:
        """save as csv

        Parameters
        ----------
        fpath : str | Path
            file path the df saved
        dropna : bool, optional
            True to save DataFrame without NaN records, by default True.
            Records outside the observed range (interpolated data) and
            records whose observed values are all NaN are removed.
        """

        save_df = self._observed_df() if dropna else self.df
        save_df.to_csv(fpath, index=False)

    def plot_emagram(self, save_dir: str | Path) -> None:
        """plot emagram

        Parameters
        ----------
        save_dir : str | Path
            fig dir
        """

        save_dir = Path(save_dir)
        save_dir.mkdir(parents=True, exist_ok=True)
        save_fpath = save_dir / Path(f"{self.sonde_no}.png")
        plot_tmp_emagram(
            p=self.p,
            t=self.t,
            td=self.td,
            u=self.u,
            v=self.v,
            save_fpath=save_fpath,
            title=f"{self.sonde_no}",
        )

    def __str__(self) -> str:

        return f"Sonde(sonde_no={self.sonde_no}, launch_time={self.launch_time}, product_name={self.product_name}, num_records={len(self.df)})"

    def _repr_html_(self):

        df = self._observed_df() if self.interp is not None else self.df
        # format only the shown rows, on a copy so that self.df is unchanged.
        df = df.head().copy()
        df["Time"] = df["Time"].dt.strftime("%Y-%m-%d %H:%M:%S")

        return dedent(f"""
        sonde No={self.sonde_no}, launch time={self.launch_time}, product name={self.product_name}
        {df.to_html(float_format="{:.2f}".format)}
        """).strip()
