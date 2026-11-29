#! /usr/bin/env python3

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
import html
import numpy as np
from pathlib import Path
from tqdm import tqdm
import warnings
import xarray as xr

from .sonde import Sonde, validate_interp_args


@dataclass(frozen=True)
class Sondeset:
    """
    Collection of radiosonde profiles.

    Load one or more raw sonde files, apply quality control, and optionally
    interpolate them onto a common pressure or height axis.

    Parameters
    ----------
    fpath : str | Path | list[str | Path]
        path, or list of paths, to raw files (``F*S*.CSV``) or directories
        containing them (the extension is case-insensitive). Each file is
        loaded only once.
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

    fpath: str | Path | list[str | Path]
    rm_descending: bool = False
    interp: str | None = None
    interp_pmin: float = 50.0
    interp_pmax: float = 1100.0
    interp_dp: float = 1.0
    interp_zmin: float = 0.0
    interp_zmax: float = 20000.0
    interp_dz: float = 10.0
    sonde_no: list[str] = field(init=False, repr=False)
    launch_time: list[datetime] = field(init=False, repr=False)
    sonde: list[Sonde] = field(init=False, repr=False)
    _ds: xr.Dataset = field(init=False, repr=False)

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

        if isinstance(self.fpath, (str, Path)):
            fpath_list = [Path(self.fpath)]
        else:
            fpath_list = [Path(f) for f in self.fpath]

        raw_fpath_list = []
        for f in fpath_list:
            if f.is_dir():
                raw_fpath_list += sorted(
                    p for p in f.glob("F*S*.*") if p.suffix.lower() == ".csv"
                )
            elif f.exists():
                raw_fpath_list.append(f)
            else:
                raise FileNotFoundError(f"No such file or directory: {f}")

        # load each file only once even if it is given more than once.
        unique_fpath_list = []
        seen = set()
        for f in raw_fpath_list:
            key = f.resolve()
            if key not in seen:
                seen.add(key)
                unique_fpath_list.append(f)
        raw_fpath_list = unique_fpath_list

        if len(raw_fpath_list) == 0:
            raise FileNotFoundError(
                f"No sonde data files (F*S*.CSV) found in {[str(f) for f in fpath_list]}."
            )

        sondes = []

        fpath_loop = (
            raw_fpath_list if len(raw_fpath_list) == 1 else tqdm(raw_fpath_list)
        )
        for f in fpath_loop:
            sondes.append(
                Sonde(
                    f,
                    rm_descending=self.rm_descending,
                    interp=self.interp,
                    interp_pmin=self.interp_pmin,
                    interp_pmax=self.interp_pmax,
                    interp_dp=self.interp_dp,
                    interp_zmin=self.interp_zmin,
                    interp_zmax=self.interp_zmax,
                    interp_dz=self.interp_dz,
                )
            )

        sondes.sort(key=lambda x: x.launch_time)

        object.__setattr__(self, "sonde", sondes)

        # sonde no.
        sonde_no = []
        for s in sondes:
            sonde_no.append(s.sonde_no)

        object.__setattr__(self, "sonde_no", sonde_no)

        duplicated = sorted({x for x in sonde_no if sonde_no.count(x) > 1})
        if duplicated:
            warnings.warn(
                f"Sonde No. {duplicated} appear in more than one file. "
                "Indexing by sonde No. returns the first one."
            )

        # launch time
        launch_time = []
        for s in sondes:
            launch_time.append(s.launch_time)

        object.__setattr__(self, "launch_time", launch_time)

        # create interpolated xr.Dataset
        if self.interp is not None:
            # vertical axis of the interpolated data: "z" (Height) or "p" (Prs).
            axis_name = self.interp
            axis_col = "Height" if self.interp == "z" else "Prs"

            data_vars = {}
            for old_name, new_name in {
                "Prs": "p",
                "Height": "z",
                "Tmp": "tmp",
                "WD": "wd",
                "WS": "ws",
                "Hum": "rh",
            }.items():
                if old_name == axis_col:
                    continue
                arr = np.array([s.df[old_name].values for s in self.sonde])
                data_vars[new_name] = (("n", axis_name), arr)

            data_vars["launch_time"] = ("n", self.launch_time)
            data_vars["time"] = (
                ("n", axis_name),
                np.array([s.df["Time"].values for s in self.sonde]),
            )

            ds = xr.Dataset(
                data_vars=data_vars,
                coords={
                    "n": self.sonde_no,
                    axis_name: self.sonde[0].df[axis_col].values,
                },
            )

            object.__setattr__(self, "_ds", ds)

    @property
    def ds(self) -> xr.Dataset:
        """interpolated and combined dataset

        Returns
        -------
        xr.Dataset
            dataset with dimensions (n, z) or (n, p)

        Raises
        ------
        ValueError
            if ``interp`` is None
        """

        if self.interp is None:
            raise ValueError(
                "ds is available only when interp is 'p' or 'z'. "
                "Create the Sondeset with interp='p' or interp='z'."
            )
        return self._ds

    def __getitem__(self, key: int | str | slice) -> Sonde | list[Sonde]:
        """get profiles by index, sonde No. or slice

        Parameters
        ----------
        key : int | str | slice
            index (int), sonde No. (str), or slice of indices

        Returns
        -------
        Sonde | list[Sonde]
            a Sonde for int or str, a list of Sonde for slice
        """

        if isinstance(key, (int, np.integer)) and not isinstance(key, bool):
            return self.sonde[key]
        elif isinstance(key, slice):
            return self.sonde[key]
        elif isinstance(key, str):
            if key in self.sonde_no:
                return self.sonde[self.sonde_no.index(key)]
            raise KeyError(f"Sonde No. {key!r} not found. Available: {self.sonde_no}")
        else:
            raise TypeError(
                f"Sondeset indices must be int, str or slice, not {type(key).__name__}."
            )

    def __iter__(self) -> Iterator[Sonde]:

        return iter(self.sonde)

    def __len__(self) -> int:

        return len(self.sonde)

    def _interp_str(self) -> str:

        if self.interp == "z":
            return f"interp z: zmin={self.interp_zmin}, zmax={self.interp_zmax}, dz={self.interp_dz}"
        elif self.interp == "p":
            return f"interp p: pmin={self.interp_pmin}, pmax={self.interp_pmax}, dp={self.interp_dp}"
        return ""

    def __str__(self) -> str:

        nums = ", ".join(f'"{x}"' for x in self.sonde_no)
        lines = [f"N={len(self)}, sonde_no=[{nums}]", self._interp_str()]
        return "\n".join(line for line in lines if line)

    def _repr_html_(self) -> str:

        return "<br>".join(html.escape(line) for line in str(self).splitlines())
