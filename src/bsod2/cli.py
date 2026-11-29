#! /usr/bin/env python3

import argparse
from collections import Counter
from pathlib import Path

from .sondeset import Sondeset


def qc(args) -> None:

    ss = Sondeset(args.input, interp=args.interp)

    args.output.mkdir(parents=True, exist_ok=True)
    counts = Counter(ss.sonde_no)
    used_names = set()
    for s in ss:
        stem = s.sonde_no
        if counts[s.sonde_no] > 1:
            stem += f"_{s.launch_time:%Y%m%dT%H%M%S}"
        name = f"{stem}.csv"
        suffix = 2
        while name in used_names:
            name = f"{stem}_{suffix}.csv"
            suffix += 1
        used_names.add(name)
        s.save_df(args.output / name)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="bsod2", description="Quality control command for radiosonde data."
    )

    parser.set_defaults(func=qc)

    parser.add_argument(
        "input",
        type=Path,
        help="Path to the input radiosonde data file or directory.",
    )
    parser.add_argument(
        "output",
        type=Path,
        help="Path to save the quality-controlled data directory.",
    )
    parser.add_argument(
        "--interp",
        type=str,
        choices=["p", "z"],
        help="If specified, interpolate along pressure ('p') or height ('z').",
        default=None,
    )

    args = parser.parse_args()
    try:
        args.func(args)
    except FileNotFoundError as e:
        parser.error(str(e))
