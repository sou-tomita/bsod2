# Examples

## Sample data

The [sample data](https://github.com/sou-tomita/bsod2/tree/master/sample/Seisuimaru2407) was observed in the Seisui-maru 2407 cruise
(2024年度　三重大学　陸海空・環境科学実習).

- [Raw data](https://github.com/sou-tomita/bsod2/tree/master/sample/Seisuimaru2407/raw_data)
- [Field book (PDF)](https://github.com/sou-tomita/bsod2/blob/master/sample/Seisuimaru2407/2407オペレーター野帳.pdf)

The notebooks below are in the [`sample/`](https://github.com/sou-tomita/bsod2/tree/master/sample) directory of the repository.
Each one needs a few packages in addition to bsod2.

## Emagram

![emagram](../images/emagram.png){ width="400" }

Additional dependencies: matplotlib, metpy, numpy.
See [Emagram](emagram.ipynb).

## z vs. sonde variables

![vertical profile of observed sonde variables](../images/vertical_profile.png){ width="600" }

Additional dependencies: matplotlib, numpy.
See [z vs. sonde variables](z_vs_var.ipynb).

## Interactive profiles

![interactive plot of sonde variables](../images/interactive_profile_plotly.png){ width="600" }

Vertical profiles and flight trajectories of one or more raw data directories plotted with Plotly.
All the data are embedded in the figures, so they can be operated in an HTML page without Python:

- Profiles: switch the variable of each panel and the vertical axis (height or pressure) with the dropdowns,
  and zoom by dragging (not beyond the range of each variable).
- Trajectories: on a 2D map (pan, zoom, change the background map) and in 3D with terrain (rotate, zoom).
  Boundary lines over the sea are not drawn.
- Show/hide profiles by clicking the legend, and the legend itself with the *Legend on/off* button.
  The plotted profiles can also be limited by the launch time.

The figures are also saved as a standalone HTML file.

Additional dependencies: numpy, plotly, pillow.
See [Interactive profiles](interactive_profile_plotly.ipynb).

## Time-z cross section

![time-z cross section of relative humidity](../images/vert_csec.png){ width="600" }

Additional dependencies: matplotlib.
See [Time-z cross section](vertical_csec.ipynb).

## 2D/3D trajectories

![2D trajectories](../images/trj2d.png){ width="300" }
![3D trajectories](../images/trj3d.png){ width="300" }

![animation of 3D trajectories](../images/trj3d_animation.gif){ width="600" }

Additional dependencies: matplotlib, cartopy, pygmt, imageio, tqdm.
See [2D/3D trajectories](trajectory.ipynb).
