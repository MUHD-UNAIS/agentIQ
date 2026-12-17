import unittest

from engine.adaptive_task_selector import (
    load_item_bank,
    select_task
)

from engine.irt_model import item_information


def make_item(
    task_id,
    b,
    a=1.0,
    capability="bug_localization"
):

    return {
        "task_id": task_id,
        "difficulty": "medium",
        "capabilities": [capability],
        "irt_parameters": {
            "a": a,
            "b": b
        }
    }


class TestAdaptiveTaskSelector(unittest.TestCase):

    def setUp(self):

        self.items = [
            make_item("easy-task", -2),
            make_item("medium-task", 0),
            make_item("hard-task", 2)
        ]

    def test_01_maximum_information(self):

        selected = select_task(
            self.items,
            theta=0
        )

        self.assertEqual(
            selected["task_id"],
            "medium-task"
        )

    def test_02_ability_sensitive_selection(self):

        low = select_task(
            self.items,
            theta=-2
        )

        high = select_task(
            self.items,
            theta=2
        )

        self.assertEqual(
            low["task_id"],
            "easy-task"
        )

        self.assertEqual(
            high["task_id"],
            "hard-task"
        )

    def test_03_discrimination_sensitivity(self):

        items = [
            make_item("low-information", 0, a=0.5),
            make_item("high-information", 0, a=2.0)
        ]

        selected = select_task(
            items,
            theta=0
        )

        self.assertEqual(
            selected["task_id"],
            "high-information"
        )

    def test_04_answered_task_exclusion(self):

        selected = select_task(
            self.items,
            theta=0,
            answered_task_ids={
                "medium-task"
            }
        )

        self.assertNotEqual(
            selected["task_id"],
            "medium-task"
        )

    def test_05_capability_filtering(self):

        items = self.items + [
            make_item(
                "multi-file-task",
                1,
                capability="multi_file_coordination"
            )
        ]

        selected = select_task(
            items,
            theta=0,
            target_capability="multi_file_coordination"
        )

        self.assertEqual(
            selected["task_id"],
            "multi-file-task"
        )

    def test_06_allowed_item_pool(self):

        selected = select_task(
            self.items,
            theta=0,
            allowed_task_ids={
                "hard-task"
            }
        )

        self.assertEqual(
            selected["task_id"],
            "hard-task"
        )

    def test_07_exhausted_item_pool(self):

        selected = select_task(
            self.items,
            theta=0,
            answered_task_ids={
                item["task_id"]
                for item in self.items
            }
        )

        self.assertIsNone(selected)

    def test_08_invalid_inputs(self):

        with self.assertRaises(ValueError):

            select_task(
                self.items,
                theta=float("nan")
            )

        with self.assertRaises(ValueError):

            select_task(
                self.items,
                theta=0,
                target_capability="unknown"
            )

        with self.assertRaises(ValueError):

            select_task(
                self.items,
                theta=0,
                allowed_task_ids={"unknown-task"}
            )

    def test_09_deterministic_tie_breaking(self):

        items = [
            make_item("task-b", 0),
            make_item("task-a", 0)
        ]

        selected = select_task(
            items,
            theta=0
        )

        self.assertEqual(
            selected["task_id"],
            "task-a"
        )

    def test_10_benchmark_integration(self):

        items = load_item_bank()

        for theta in [-2, -1, 0, 1, 2]:

            selected = select_task(
                items,
                theta=theta
            )

            maximum_information = max(
                item_information(
                    theta,
                    item["irt_parameters"]["a"],
                    item["irt_parameters"]["b"]
                )
                for item in items
            )

            self.assertAlmostEqual(
                selected["information"],
                maximum_information
            )

        print(
            f"\nValidated adaptive selection "
            f"across {len(items)} benchmark items."
        )


if __name__ == "__main__":

    print("=" * 60)
    print("AGENT IQ - ADAPTIVE TASK SELECTOR TEST")
    print("=" * 60)

    unittest.main(verbosity=2)