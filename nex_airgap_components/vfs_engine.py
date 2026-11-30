"""
vfs_engine.py - RAM-Only Inode Filesystem, Checkpoints & Speculative Branching.
Zero disk I/O; complete physical memory isolation.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Set, Union
from pathlib import Path

from .models import AirgapReceipt, GrepReceipt, ReceiptStatusTag, SliceReceipt, VfsFileListReceipt
from .airgap_eval import execute_airgap_eval
from .slicer import grep_file, slice_file
from .ingestion import fetch_to_vfs, html_table_to_duckdb


class AirgapVFS:
    """
    In-Memory RAM Virtual Filesystem and Token Firewall.
    Maintains isolated byte and string inodes in physical memory with zero disk touch.
    Supports atomic snapshot checkpointing, rollbacks, and speculative branching.
    """

    def __init__(self) -> None:
        self.files: Dict[str, Union[str, bytes]] = {}
        self.checkpoints: Dict[str, Dict[str, Union[str, bytes]]] = {}
        self.branches: Dict[str, Dict[str, Union[str, bytes]]] = {"main": {}}
        self.current_branch: str = "main"

    def write(self, path: str, content: Union[str, bytes]) -> int:
        norm = os.path.normpath(path).lstrip("/\\")
        self.files[norm] = content
        self.branches[self.current_branch][norm] = content
        return len(content) if isinstance(content, bytes) else len(content.encode("utf-8", errors="replace"))

    def read(self, path: str) -> Union[str, bytes]:
        norm = os.path.normpath(path).lstrip("/\\")
        if norm not in self.files:
            raise KeyError(f"File '{norm}' not found in RAM VFS. Tracked files: {list(self.files.keys())}")
        return self.files[norm]

    def read_text(self, path: str) -> str:
        data = self.read(path)
        if isinstance(data, str):
            return data
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            return data.decode("latin-1", errors="replace")

    def exists(self, path: str) -> bool:
        norm = os.path.normpath(path).lstrip("/\\")
        return norm in self.files

    def list_files(self) -> VfsFileListReceipt:
        return VfsFileListReceipt(
            active_branch=self.current_branch,
            total_files=len(self.files),
            files=sorted(list(self.files.keys())),
            checkpoints=sorted(list(self.checkpoints.keys())),
            branches=sorted(list(self.branches.keys())),
        )

    def checkpoint(self, tag: str) -> int:
        self.checkpoints[tag] = dict(self.files)
        return len(self.files)

    def rollback(self, tag: str) -> List[str]:
        if tag not in self.checkpoints:
            raise KeyError(f"Checkpoint '{tag}' does not exist. Available: {list(self.checkpoints.keys())}")
        self.files = dict(self.checkpoints[tag])
        self.branches[self.current_branch] = dict(self.files)
        return sorted(list(self.files.keys()))

    def create_branch(self, branch_name: str) -> str:
        self.branches[branch_name] = dict(self.files)
        self.current_branch = branch_name
        return branch_name

    def switch_branch(self, branch_name: str) -> List[str]:
        if branch_name not in self.branches:
            raise KeyError(f"Branch '{branch_name}' does not exist. Available: {list(self.branches.keys())}")
        self.current_branch = branch_name
        self.files = dict(self.branches[branch_name])
        return sorted(list(self.files.keys()))

    def purge(self) -> None:
        self.files.clear()
        self.checkpoints.clear()
        self.branches = {"main": {}}
        self.current_branch = "main"

    # Forwarding methods for unified API facade
    def eval(self, script: str, output_path: Optional[str] = None) -> AirgapReceipt:
        return execute_airgap_eval(self, script, output_path=output_path)

    def slice(self, path: str, start_line: int = 1, line_count: int = 40) -> SliceReceipt:
        return slice_file(self, path, start_line=start_line, line_count=line_count)

    def grep(self, path: str, pattern: str, max_matches: int = 10) -> GrepReceipt:
        return grep_file(self, path, pattern=pattern, max_matches=max_matches)

    def fetch(self, url: str, vfs_path: str, timeout: float = 30.0) -> AirgapReceipt:
        return fetch_to_vfs(self, url, vfs_path, timeout=timeout)

    def table_to_duckdb(self, vfs_html_path: str, duckdb_path: str, target_table: str, keyword: str = "") -> dict:
        return html_table_to_duckdb(self, vfs_html_path, duckdb_path, target_table, keyword=keyword)
