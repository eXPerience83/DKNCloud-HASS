"""Keep required workflows' concurrency groups isolated by event and run."""

import unittest
from pathlib import Path

import yaml

GROUP = (
    "${{ github.workflow }}-${{ github.event_name == 'pull_request' "
    "&& format('pr-{0}', github.event.pull_request.number) "
    "|| format('run-{0}-{1}', github.run_id, github.run_attempt) }}"
)
CANCEL = "${{ github.event_name == 'pull_request' }}"


class ConcurrencyContractTest(unittest.TestCase):
    def assert_concurrency(self, workflow: str) -> None:
        concurrency = yaml.safe_load(workflow)["concurrency"]
        self.assertEqual(concurrency["group"], GROUP)
        self.assertEqual(concurrency["cancel-in-progress"], CANCEL)

    def test_required_workflows_use_pr_only_cancellation(self) -> None:
        root = Path(__file__).resolve().parents[1]
        for name in ("tests.yml", "ha-minimum-compatibility.yml"):
            with self.subTest(workflow=name):
                self.assert_concurrency((root / ".github/workflows" / name).read_text())

    def test_inactive_expressions_do_not_satisfy_contract(self) -> None:
        for name in ("tests.yml", "ha-minimum-compatibility.yml"):
            path = Path(__file__).resolve().parents[1] / ".github/workflows" / name
            original = path.read_text()
            for old, new in ((GROUP, "incorrect-group"), (CANCEL, "true")):
                with self.subTest(workflow=name, setting=old):
                    modified = original.replace(old, new, 1)
                    modified += f'\n# {old}\nextra-value: "{old}"\n'
                    with self.assertRaises(AssertionError):
                        self.assert_concurrency(modified)


if __name__ == "__main__":
    unittest.main()
