# bsod2

BSoD2 (BalloonScope on Deck 2) is a command line interface and Python package for reading, processing, and plotting radiosonde data.

<p align="center">
<img src="images/emagram.png" alt="emagram" width="200"/>
<img src="images/trj2d.png" alt="RH 2D trajectory" width="200"/><br>
<img src="images/trj3d_animation.gif" alt="RH 3D trajectory" width="400"/>
</p>

## Installation

This package can be installed from [PyPI](https://pypi.org/project/bsod2/).

```bash
pip install bsod2
```

Python 3.11 or later is required.

## What it does

The package provides the `bsod2.Sondeset` class, which

- reads raw radiosonde files (`F*S*.CSV`),
- performs quality control,
- optionally interpolates profiles onto a common pressure or height axis,
- exports the results as CSV or as an `xarray.Dataset`, and
- plots emagrams.

The same quality control is available from the command line as the `bsod2` command.

## 3D trajectories on a map

[![3D radiosonde flight trajectories over a terrain map](images/trajectory_3d_map.png)](examples/interactive_profile_plotly.ipynb)

Explore flight trajectories above a terrain map in the
[interactive Plotly example](examples/interactive_profile_plotly.ipynb).
Rotate and zoom the view, toggle individual flights in the legend, and hover
over a trajectory to inspect its observations. Dotted lines show the ground
projections of the trajectories.

See [3D trajectories on a map](examples/index.md#3d-trajectories-on-a-map)
for the notebook settings and additional dependencies.

## Where to go next

- [Command line interface](cli.md): quality-control a directory of raw files in one command.
- [Python module](python.md): use `Sondeset` and `Sonde` from Python.
- [Examples](examples/index.md): notebooks using the sample data.
- [API reference](api.md): all parameters and accessors.

A simple usage guide in Japanese is available on the author's website:
[bsod2 ラジオゾンデ観測データ品質管理ツール](https://www.sou-tomita.net/bsod2/).

## License

This project is distributed under the terms of the GNU General Public License, Version 3 (GPLv3).
See the [LICENSE](https://github.com/sou-tomita/bsod2/blob/master/LICENSE) file for details.
