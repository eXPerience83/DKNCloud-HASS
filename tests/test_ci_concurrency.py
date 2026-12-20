"""Keep required workflows' concurrency groups isolated by event and run."""

import unittest
from pathlib import Path


class ConcurrencyContractTest(unittest.TestCase):
    def test_required_workflows_use_pr_only_cancellation(self) -> None:
        root = Path(__file__).resolve().parents[1]
        group = (
            "  group: ${{ github.workflow }}-${{ github.event_name == 'pull_request' "
            "&& format('pr-{0}', github.event.pull_request.number) "
            "|| format('run-{0}-{1}', github.run_id, github.run_attempt) }}"
        )
        for name in ("tests.yml", "ha-minimum-compatibility.yml"):
            with self.subTest(workflow=name):
                workflow = (root / ".github/workflows" / name).read_text()
                self.assertIn(group, workflow)
                self.assertIn(
                    "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}",
                    workflow,
                )


if __name__ == "__main__":
    unittest.main()
