"""The question order that fills the columns of the printed pages (``--pack-questions``).

Questions keep their content; only their order changes, the same in every model. The heights come
from the browser (``print_layout.measure_question_layout``), and ``pack_columns`` distributes the
questions over the columns of as few pages as it can, with the rule the pagination follows
(``print_layout.keep_questions_within_pages``): a page takes questions while they fit in its
columns, in order, and the first page has less room, under the custom header.
"""
import math
import random
from typing import Dict, List, Optional


def pack_columns(heights: Dict[str, float], columns: int, column_height: float, first_column_height: float,
                 tries: int = 2000, seed: int = 0) -> Optional[List[List[str]]]:
    """Questions per column, in printing order, for the fewest pages; ``None`` if one does not fit.

    ``heights`` maps a question key to its height in its column (with its spacing); each page has
    ``columns`` columns of ``column_height``, the first page of ``first_column_height``. Best fit
    over decreasing orders, randomly perturbed (deterministic with ``seed``): every question goes to
    the column with most room that takes it, and of the packings that fit the one whose fullest
    column has most room left wins. In a column the tallest question goes first, so that the
    previous column, nearly full, cannot take it and the questions stay in their columns.
    """
    if not heights:
        return []
    if columns < 1 or max(heights.values()) > max(column_height, 0):
        return None
    total = sum(heights.values())
    first = max(first_column_height, 0) * columns
    lower_bound = 1 + max(0, math.ceil((total - first) / (columns * column_height)))
    keys = sorted(heights, key=lambda k: (-heights[k], str(k)))
    rng = random.Random(seed)
    for n_pages in range(lower_bound, lower_bound + 4):
        caps = [first_column_height] * columns + [column_height] * columns * (n_pages - 1)
        best = None
        for attempt in range(tries):
            order = keys if attempt == 0 else sorted(keys, key=lambda k: -heights[k] * rng.uniform(0.7, 1.3))
            load = [0.0] * len(caps)
            cols: List[List[str]] = [[] for _ in caps]
            for key in order:
                fits = [c for c in range(len(caps)) if load[c] + heights[key] <= caps[c]]
                if not fits:
                    break
                c = max(fits, key=lambda c: caps[c] - load[c])
                cols[c].append(key)
                load[c] += heights[key]
            else:
                room = min(cap - used for cap, used in zip(caps, load) if used > 0)
                if best is None or room > best[0]:
                    best = (room, cols)
        if best is not None:
            return [sorted(col, key=lambda k: (-heights[k], str(k))) for col in best[1] if col]
    return None
