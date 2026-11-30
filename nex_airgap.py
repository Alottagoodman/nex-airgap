#!/usr/bin/env python3
"""
nex_airgap.py - Pure Orchestrator Shell & CLI Entrypoint (<= 150 LOC Ceiling).
The Cognitive Air-Gap Virtual Filesystem & Token Firewall Engine.
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
from pathlib import Path
from typing import Any, List

import nex_airgap_components as _comp
from nex_init.router import install_parent_proxy

__version__ = "0.1.0"

AirgapVFS = _comp.AirgapVFS
execute_airgap_eval = _comp.execute_airgap_eval
slice_file = _comp.slice_file
grep_file = _comp.grep_file
fetch_to_vfs = _comp.fetch_to_vfs
html_table_to_duckdb = _comp.html_table_to_duckdb

_CLI_SESSION_FILE = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / ".nex_airgap_cli_session.dat"


def _load_cli_vfs() -> Any:
    vfs = AirgapVFS()
    if _CLI_SESSION_FILE.is_file():
        try:
            data = pickle.loads(_CLI_SESSION_FILE.read_bytes())
            vfs.files = data.get("files", {})
            vfs.checkpoints = data.get("checkpoints", {})
            vfs.branches = data.get("branches", {"main": {}})
            vfs.current_branch = data.get("current_branch", "main")
        except Exception:
            pass
    return vfs


def _save_cli_vfs(vfs: Any) -> None:
    try:
        payload = {
            "files": vfs.files,
            "checkpoints": vfs.checkpoints,
            "branches": vfs.branches,
            "current_branch": vfs.current_branch,
        }
        _CLI_SESSION_FILE.write_bytes(pickle.dumps(payload))
    except Exception:
        pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nex-airgap",
        description="Cognitive Air-Gap Virtual Filesystem & Token Firewall for LLM Ingestion.",
    )
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    # 1. Fetch
    p_fetch = subparsers.add_parser("fetch", help="Ingest URL payload directly into RAM VFS.")
    p_fetch.add_argument("url", help="Target URL to fetch.")
    p_fetch.add_argument("--vfs-path", "-p", required=True, help="Destination path inside RAM VFS.")

    # 2. Slice
    p_slice = subparsers.add_parser("slice", help="Extract bounded line slice (<= 4,000 chars) from VFS file.")
    p_slice.add_argument("vfs_path", help="Path inside RAM VFS.")
    p_slice.add_argument("--start", "-s", type=int, default=1, help="Starting line number (default: 1).")
    p_slice.add_argument("--lines", "-l", type=int, default=40, help="Line count to extract (default: 40).")

    # 3. Eval
    p_eval = subparsers.add_parser("eval", help="Execute Python code against RAM VFS with zero-context receipt.")
    p_eval.add_argument("script", help="Python code string to execute against global 'vfs'.")
    p_eval.add_argument("--out", "-o", default=None, help="Optional output path inside RAM VFS.")

    # 4. Grep
    p_grep = subparsers.add_parser("grep", help="High-speed regex search across a RAM VFS file.")
    p_grep.add_argument("vfs_path", help="Path inside RAM VFS.")
    p_grep.add_argument("--pattern", "-p", required=True, help="Regex pattern to search.")
    p_grep.add_argument("--max-matches", "-m", type=int, default=10, help="Maximum matching lines to return.")

    # 5. Reset CLI session
    subparsers.add_parser("reset", help="Wipe ephemeral CLI session spool.")

    return parser


def run_cli(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.subcommand == "reset":
        if _CLI_SESSION_FILE.is_file():
            _CLI_SESSION_FILE.unlink(missing_ok=True)
        sys.stdout.write("[+] Ephemeral CLI session reset.\n")
        return 0

    vfs = _load_cli_vfs()

    try:
        if args.subcommand == "fetch":
            receipt = vfs.fetch(args.url, args.vfs_path)
            sys.stdout.write(json.dumps(receipt.model_dump(), indent=2) + "\n")
        elif args.subcommand == "slice":
            sl = vfs.slice(args.vfs_path, start_line=args.start, line_count=args.lines)
            sys.stdout.write(json.dumps(sl.model_dump(), indent=2) + "\n")
        elif args.subcommand == "eval":
            receipt = vfs.eval(args.script, output_path=args.out)
            sys.stdout.write(json.dumps(receipt.model_dump(), indent=2) + "\n")
        elif args.subcommand == "grep":
            gr = vfs.grep(args.vfs_path, pattern=args.pattern, max_matches=args.max_matches)
            sys.stdout.write(json.dumps(gr.model_dump(), indent=2) + "\n")
        _save_cli_vfs(vfs)
        return 0
    except Exception as exc:
        sys.stderr.write(f"[FATAL] Air-gap execution error: {exc}\n")
        return 1


def main() -> None:
    sys.exit(run_cli(sys.argv[1:]))


__getattr__, __dir__, __all__ = install_parent_proxy(globals(), __file__, __name__)

if __name__ == "__main__":
    main()