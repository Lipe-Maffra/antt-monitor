from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from antt_monitor.services.state_service import StateService


class StateServiceTest(unittest.TestCase):
    def test_save_writes_state_and_can_load_it_back(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            state_file = Path(temp_dir) / "state" / "antt_state.json"
            service = StateService(state_file, max_seen_keys=10)

            service.save({"seen_keys": ["a", "b"], "last_key": "b"})

            self.assertEqual(service.load()["seen_keys"], ["a", "b"])
            self.assertFalse(state_file.with_suffix(".json.tmp").exists())

    def test_load_backs_up_invalid_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            state_file = Path(temp_dir) / "antt_state.json"
            state_file.write_text("{invalid json", encoding="utf-8")
            service = StateService(state_file, max_seen_keys=10)

            self.assertEqual(service.load(), {})

            backup_file = state_file.with_suffix(".json.invalid")
            self.assertTrue(backup_file.exists())
            self.assertEqual(backup_file.read_text(encoding="utf-8"), "{invalid json")
            self.assertFalse(state_file.exists())

    def test_merge_seen_keys_keeps_order_and_limit(self) -> None:
        service = StateService(Path("unused.json"), max_seen_keys=3)

        merged = service.merge_seen_keys(["a", "b"], ["b", "c", "d"])

        self.assertEqual(merged, ["b", "c", "d"])
        json.dumps(merged)


if __name__ == "__main__":
    unittest.main()
