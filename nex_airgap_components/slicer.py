"""
slicer.py - Bounded Micro-Slicing & High-Speed In-RAM Regex Grep Inspector.
Enforces the hard <= 4,000 character safety ceiling to eliminate context bloating.
"""
from __future__ import annotations

import re
from typing import List, TYPE_CHECKING

from .models import GrepMatch, GrepReceipt, SliceReceipt

if TYPE_CHECKING:
    from .vfs_engine import AirgapVFS

MAX_SLICE_CHARS = 4000


def slice_file(
    vfs: AirgapVFS,
    path: str,
    start_line: int = 1,
    line_count: int = 40,
    max_chars: int = MAX_SLICE_CHARS,
) -> SliceReceipt:
    raw_text = vfs.read_text(path)
    lines = raw_text.splitlines()
    total = len(lines)

    start = max(1, start_line)
    count = max(1, min(line_count, 100))
    window = lines[start - 1 : start - 1 + count]
    joined = "\n".join(window)

    truncated = False
    if len(joined) > max_chars:
        joined = joined[:max_chars] + f"\n... [TRUNCATED: Exceeded {max_chars} char safety ceiling. Use airgap_eval for large data]"
        truncated = True

    end = min(total, start + len(window) - 1)
    return SliceReceipt(
        vfs_path=path,
        total_lines=total,
        window_start=start,
        window_end=end,
        content=joined,
        is_truncated=truncated,
    )


def grep_file(
    vfs: AirgapVFS,
    path: str,
    pattern: str,
    max_matches: int = 10,
) -> GrepReceipt:
    raw_text = vfs.read_text(path)
    rx = re.compile(pattern, re.IGNORECASE)
    matches: List[GrepMatch] = []

    for idx, line in enumerate(raw_text.splitlines(), start=1):
        if rx.search(line):
            matches.append(GrepMatch(line_num=idx, text=line.strip()[:180]))
            if len(matches) >= max_matches:
                break

    return GrepReceipt(
        vfs_path=path,
        pattern=pattern,
        match_count=len(matches),
        matches=matches,
    )
