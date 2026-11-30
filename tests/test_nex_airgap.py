"""
test_nex_airgap.py - 8/8 Acceptance & Verification Test Suite for nex-airgap.
Self-anchors sys.path to repo root for zero-config direct CLI execution.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import nex_airgap
import nex_airgap_components as _comp


class TestNexAirgapCore(unittest.TestCase):
    def setUp(self) -> None:
        self.vfs = nex_airgap.AirgapVFS()

    def test_01_vfs_write_read_bytes(self) -> None:
        payload = b"BINARY_PAYLOAD_ABC_123"
        bytes_written = self.vfs.write("test.bin", payload)
        self.assertEqual(bytes_written, len(payload))
        self.assertEqual(self.vfs.read("test.bin"), payload)
        self.assertTrue(self.vfs.exists("test.bin"))

    def test_02_checkpoint_and_rollback(self) -> None:
        self.vfs.write("doc1.txt", "Initial State")
        self.vfs.checkpoint("baseline")

        # Mutate state
        self.vfs.write("doc1.txt", "Mutated State")
        self.vfs.write("doc2.txt", "Second File")
        self.assertEqual(len(self.vfs.list_files().files), 2)

        # Roll back to baseline
        restored = self.vfs.rollback("baseline")
        self.assertEqual(restored, ["doc1.txt"])
        self.assertEqual(self.vfs.read_text("doc1.txt"), "Initial State")
        self.assertFalse(self.vfs.exists("doc2.txt"))

    def test_03_branching_isolation(self) -> None:
        self.vfs.write("base.txt", "Main branch data")
        self.vfs.create_branch("feature_sim")
        self.vfs.write("feature.txt", "Feature data")

        self.assertEqual(self.vfs.current_branch, "feature_sim")
        self.assertTrue(self.vfs.exists("feature.txt"))

        self.vfs.switch_branch("main")
        self.assertEqual(self.vfs.current_branch, "main")
        self.assertFalse(self.vfs.exists("feature.txt"))

    def test_04_airgap_eval_receipt(self) -> None:
        self.vfs.write("input.csv", "id,val\n1,100\n2,200\n3,300")
        receipt = self.vfs.eval(
            script="""
lines = vfs['input.csv'].splitlines()[1:]
total = sum(int(l.split(',')[1]) for l in lines)
vfs['output.json'] = json.dumps({'total': total})
""",
            output_path="output.json",
        )
        self.assertEqual(receipt.status, _comp.ReceiptStatusTag.SUCCESS)
        self.assertIsNotNone(receipt.sha256_digest)
        self.assertTrue(receipt.bytes_processed > 0)
        self.assertTrue(receipt.duration_ms >= 0.0)

        # Confirm VFS output
        output_data = json.loads(self.vfs.read_text("output.json"))
        self.assertEqual(output_data["total"], 600)

    def test_05_bounded_slice_ceiling(self) -> None:
        # Create a file with 10,000 characters
        large_text = "A" * 10000
        self.vfs.write("large.txt", large_text)

        sl = self.vfs.slice("large.txt", start_line=1, line_count=1)
        self.assertTrue(sl.is_truncated)
        self.assertTrue(len(sl.content) <= 4200)  # Capped + truncation sentinel

    def test_06_in_ram_regex_grep(self) -> None:
        text = "LOG_01: NOMINAL\nLOG_02: FAULT_BREACH_DETECTED\nLOG_03: NOMINAL\nLOG_04: FAULT_TIMEOUT"
        self.vfs.write("cluster.log", text)

        gr = self.vfs.grep("cluster.log", pattern=r"FAULT_[A-Z_]+", max_matches=5)
        self.assertEqual(gr.match_count, 2)
        self.assertEqual(gr.matches[0].line_num, 2)
        self.assertIn("FAULT_BREACH_DETECTED", gr.matches[0].text)
        self.assertEqual(gr.matches[1].line_num, 4)

    def test_07_binary_inode_pdf_handling(self) -> None:
        raw_pdf = b"%PDF-1.4 header simulated binary stream"
        self.vfs.write("document.pdf", raw_pdf)
        self.assertTrue(self.vfs.read("document.pdf").startswith(b"%PDF-"))

    def test_08_cli_roundtrip_execution(self) -> None:
        cli_path = Path(__file__).resolve().parent.parent / "nex_airgap.py"
        proc = subprocess.run(
            [sys.executable, str(cli_path), "eval", "vfs['cli_test.txt'] = 'CLI_OK'", "--out", "cli_test.txt"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, f"CLI stderr: {proc.stderr}")
        data = json.loads(proc.stdout)
        self.assertEqual(data["status"], "SUCCESS")
        self.assertEqual(data["vfs_path"], "cli_test.txt")


if __name__ == "__main__":
    unittest.main()
