"""
airgap_eval.py - In-Process Cognitive Air-Gap Executor & Cryptographic Receipt Issuer.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import re
import time
import traceback
from typing import Any, Dict, Optional, TYPE_CHECKING

from .models import AirgapReceipt, ReceiptStatusTag

if TYPE_CHECKING:
    from .vfs_engine import AirgapVFS


def execute_airgap_eval(
    vfs: AirgapVFS,
    script: str,
    output_path: Optional[str] = None,
) -> AirgapReceipt:
    t0 = time.perf_counter()
    exec_namespace: Dict[str, Any] = {
        "__builtins__": __builtins__,
        "vfs": vfs.files,
        "json": json,
        "re": re,
        "io": io,
        "base64": base64,
        "hashlib": hashlib,
        "math": math,
        "time": time,
    }

    try:
        compiled = compile(script, filename="<nex_airgap_eval>", mode="exec")
        exec(compiled, exec_namespace)
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        digest = None
        bytes_count = 0

        if output_path and output_path in vfs.files:
            stored = vfs.files[output_path]
            data_bytes = stored if isinstance(stored, bytes) else stored.encode("utf-8", errors="replace")
            digest = hashlib.sha256(data_bytes).hexdigest()
            bytes_count = len(data_bytes)
        else:
            # Measure sum of mutated VFS bytes
            bytes_count = sum(
                len(v) if isinstance(v, bytes) else len(v.encode("utf-8", errors="replace"))
                for v in vfs.files.values()
            )

        return AirgapReceipt(
            status=ReceiptStatusTag.SUCCESS,
            vfs_path=output_path,
            sha256_digest=digest,
            bytes_processed=bytes_count,
            duration_ms=duration_ms,
            error_message=None,
        )
    except Exception as exc:
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return AirgapReceipt(
            status=ReceiptStatusTag.ERROR,
            vfs_path=output_path,
            sha256_digest=None,
            bytes_processed=0,
            duration_ms=duration_ms,
            error_message=f"{exc}\n{traceback.format_exc()}",
        )
