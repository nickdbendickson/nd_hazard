"""0.33.18 (audit #103): arrival.sample() must reject a point OFF the grid on every side.

int() truncates toward zero, so a receptor up to one cell west of the grid's left edge or north
of its top edge got index 0 and was read as on-grid (column / row 0's arrival time, and so a
warning-time band it should not have), while the same overshoot past the east / south edge was
rejected. The index is now floored, as the depth sampler (core/nd_hazard._cell) and the Runner's
Sampler._rc already do. Pure numpy; no QGIS, no GDAL.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "core"))
import arrival as ar  # noqa: E402

# a 2 x 2 grid of 10 m cells, origin (500000, 5000000), north-up: arrival hours 1..4
arr = np.array([[1.0, 2.0], [3.0, 4.0]])
gt = (500000.0, 10.0, 0.0, 5000000.0, 0.0, -10.0)

# inside each cell
assert ar.sample(arr, gt, 500005.0, 4999995.0) == 1.0
assert ar.sample(arr, gt, 500015.0, 4999995.0) == 2.0
assert ar.sample(arr, gt, 500005.0, 4999985.0) == 3.0
assert ar.sample(arr, gt, 500019.99, 4999980.01) == 4.0
# exactly on the west / north edge is inside cell 0
assert ar.sample(arr, gt, 500000.0, 5000000.0) == 1.0

# 4 m past the WEST edge and 4 m past the NORTH edge: off the grid (used to read 1.0)
assert ar.sample(arr, gt, 499996.0, 4999995.0) is None
assert ar.sample(arr, gt, 500005.0, 5000004.0) is None
assert ar.sample(arr, gt, 499999.99, 4999995.0) is None
assert ar.sample(arr, gt, 500005.0, 5000000.01) is None
# ... and the mirror cases past the EAST / SOUTH edge stay off the grid
assert ar.sample(arr, gt, 500024.0, 4999995.0) is None
assert ar.sample(arr, gt, 500005.0, 4999976.0) is None
assert ar.sample(arr, gt, 500020.0, 4999995.0) is None
assert ar.sample(arr, gt, 500005.0, 4999980.0) is None

# the dry / nodata rules are unchanged
assert ar.sample(np.array([[ar.NODATA, -1.0], [np.nan, 0.5]]), gt, 500005.0, 4999995.0) is None
assert ar.sample(np.array([[ar.NODATA, -1.0], [np.nan, 0.5]]), gt, 500015.0, 4999995.0) is None
assert ar.sample(np.array([[ar.NODATA, -1.0], [np.nan, 0.5]]), gt, 500005.0, 4999985.0) is None
assert ar.sample(np.array([[ar.NODATA, -1.0], [np.nan, 0.5]]), gt, 500015.0, 4999985.0) == 0.5
# the masks the contour layer is cut from do not change either
masks = ar.contour_masks(arr, np.ones(arr.shape, bool))
assert [(lab, int(m.sum())) for lab, _h, m in masks] == [("1 h", 1), ("2 h", 2)], masks

print("OK (arrival.sample: a point west / north of the grid is off the grid, like east / south)")
