# Sample


### data
Sample data was observed in Seisui-maru 2407 cruise
(2024年度　三重大学　陸海空・環境科学実習).
- [raw data](Seisuimaru2407/raw_data/)
- [field book(pdf)](Seisuimaru2407/2407オペレーター野帳.pdf)

### emagram
<p align="center">
 <img src="../docs/images/emagram.png" width="400" alt="emagram">
</p>

#### additional dependencies
- matplotlib
- metpy
- numpy

See [emagram.ipynb](emagram.ipynb) for more details.

### z vs. sonde variables plot
<p align="center">
 <img src="../docs/images/vertical_profile.png" width="600" alt="vertical profile of observed sonde variables">
</p>

#### additional dependencies
- matplotlib
- numpy

See [z_vs_var.ipynb](z_vs_var.ipynb) for more details.

### interactive plot of sonde variables
<p align="center">
 <img src="../docs/images/interactive_profile_plotly.png" width="600" alt="interactive plot of sonde variables">
</p>

Vertical profiles and flight trajectories of one or more raw data directories plotted with Plotly.
All the data are embedded in the figures, so they can be operated in an HTML page without Python
(the documentation or a saved HTML file).
- Profiles: switch the variable of each panel and the vertical axis (height or pressure) with the dropdowns,
  and zoom by dragging (not beyond the range of each variable).
- Trajectories: on a 2D map (pan, zoom, change the background map) and in 3D with terrain (rotate, zoom).
  Boundary lines over the sea are not drawn.
- Show/hide profiles by clicking the legend, and the legend itself with the *Legend on/off* button.
  The plotted profiles can also be limited by the launch time.

#### additional dependencies
- numpy
- plotly
- pillow

See [interactive_profile_plotly.ipynb](interactive_profile_plotly.ipynb) for more details.

### 3D trajectories on a map

[![3D radiosonde flight trajectories over a terrain map](../docs/images/trajectory_3d_map.png)](interactive_profile_plotly.ipynb)

The [Plotly notebook](interactive_profile_plotly.ipynb) also shows flight
trajectories above a terrain map. Rotate and zoom the view, toggle flights
with the legend, and hover over trajectories to inspect the observations.
Dotted lines show their ground projections.

Set `RAW_DATA_DIRS` to your input files or directories and run the notebook,
including **3D with terrain**. Additional dependencies: numpy, plotly, pillow.
Map and elevation tiles are downloaded when generating the figure.


### time-z cross section plot
<p align="center">
  <img src="../docs/images/vert_csec.png" width="600" alt="time-z cross section of relative humidity">
</p>

#### additional dependencies
- matplotlib

See [vertical_csec.ipynb](vertical_csec.ipynb) for more details.

### 2D/3D trajectories plot
<p align="center">
  <img src="../docs/images/trj2d.png" width="300" alt="2D trajectories">
  <img src="../docs/images/trj3d.png" width="300" alt="3D trajectories">
</p>
<p align="center">
  <img src="../docs/images/trj3d_animation.gif", width="600" alt="animation of 3D trajectories">
</p>

#### additional dependencies
- matplotlib
- cartopy
- pygmt
- imageio
- tqdm

See [trajectory.ipynb](trajectory.ipynb) for more details.
