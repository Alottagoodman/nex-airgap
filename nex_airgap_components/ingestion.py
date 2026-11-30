"""
ingestion.py - Ingest Remote URLs Directly into RAM VFS & Parse Tables into DuckDB.
"""
from __future__ import annotations

import hashlib
import io
import time
import urllib.request
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from .models import AirgapReceipt, ReceiptStatusTag

if TYPE_CHECKING:
    from .vfs_engine import AirgapVFS

try:
    from pypdf import PdfReader
    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

try:
    from curl_cffi.requests import Session as CurlSession
    HAS_CURL_CFFI = True
except ImportError:
    HAS_CURL_CFFI = False

try:
    from selectolax.parser import HTMLParser
    HAS_SELECTOLAX = True
except ImportError:
    HAS_SELECTOLAX = False

try:
    import duckdb
    HAS_DUCKDB = True
except ImportError:
    HAS_DUCKDB = False


def fetch_to_vfs(
    vfs: AirgapVFS,
    url: str,
    vfs_path: str,
    timeout: float = 30.0,
) -> AirgapReceipt:
    t0 = time.perf_counter()
    raw_bytes = b""

    try:
        if HAS_CURL_CFFI:
            with CurlSession(impersonate="chrome124") as s:
                resp = s.get(url, timeout=timeout)
                raw_bytes = resp.content
        else:
            req = urllib.request.Request(url, headers={"User-Agent": "nex-airgap/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_bytes = resp.read()

        if not raw_bytes:
            raise ValueError(f"Zero bytes received from '{url}'")

        vfs.write(vfs_path, raw_bytes)
        digest = hashlib.sha256(raw_bytes).hexdigest()

        # Auto-extract text companion if PDF
        is_pdf = raw_bytes.startswith(b"%PDF-") or vfs_path.lower().endswith(".pdf")
        if is_pdf and HAS_PYPDF:
            try:
                reader = PdfReader(io.BytesIO(raw_bytes))
                extracted = "\n".join(p.extract_text() or "" for p in reader.pages)
                vfs.write(f"{vfs_path}.txt", extracted)
            except Exception:
                pass

        duration_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return AirgapReceipt(
            status=ReceiptStatusTag.SUCCESS,
            vfs_path=vfs_path,
            sha256_digest=digest,
            bytes_processed=len(raw_bytes),
            duration_ms=duration_ms,
            error_message=None,
        )
    except Exception as exc:
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return AirgapReceipt(
            status=ReceiptStatusTag.ERROR,
            vfs_path=vfs_path,
            sha256_digest=None,
            bytes_processed=0,
            duration_ms=duration_ms,
            error_message=str(exc),
        )


def html_table_to_duckdb(
    vfs: AirgapVFS,
    vfs_html_path: str,
    duckdb_path: str,
    target_table: str,
    keyword: str = "",
) -> Dict[str, Any]:
    if not HAS_DUCKDB or not HAS_SELECTOLAX:
        return {"status": "ERROR", "error": "duckdb and selectolax are required for table extraction"}

    html_text = vfs.read_text(vfs_html_path)
    parser = HTMLParser(html_text)
    found_rows: List[List[str]] = []

    for table in parser.css("table"):
        if keyword.lower() in table.text().lower():
            for tr in table.css("tr"):
                cells = [td.text(strip=True) for td in tr.css("td, th") if td.text(strip=True)]
                if cells:
                    found_rows.append(cells)
            break

    if not found_rows or len(found_rows) < 2:
        return {"status": "ERROR", "error": f"No HTML table found matching keyword '{keyword}'"}

    header = [f"col_{i}" for i in range(len(found_rows[0]))]
    with duckdb.connect(duckdb_path) as conn:
        conn.execute(
            f"CREATE OR REPLACE TABLE {target_table} AS SELECT * FROM (VALUES {tuple(found_rows[1:])}) t({','.join(header)})"
        )
        row_count = conn.execute(f"SELECT COUNT(*) FROM {target_table}").fetchone()[0]

    return {"status": "SUCCESS", "duckdb_table": target_table, "rows_loaded": row_count, "columns": header}
