# Common types

import numpy as _np

Float = float|_np.float64
Int = int|_np.int64

CoordPair = tuple[Float, Float]
QueryInterval = tuple[Float, Float]
QueryCriteriaResult = dict[str, list[str]]
