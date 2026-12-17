import unittest

from engine.adaptive_stopping import (
    StoppingPolicy,
    AdaptiveController
)


def make_snapshot(
    count,
    sd,
    status="active"
):

    return {
        "total_responses": count,
        "posterior_sd": sd,
        "status": status
    }


def make_items(count=5):

    return [
        {
            "task_id": f"task-{index}",
            "difficulty": "medium",
            "capabilities": ["bug_localization"],
            "irt_parameters": {
                "a": 1.0,
                "b": 0.0
            }
        }
        for index in range(count)
    ]


class TestAdaptiveStopping(unittest.TestCase):

    def test_01_invalid_configuration(self):

        with self.assertRaises(ValueError):

            StoppingPolicy(min_tasks=0)

        with self.assertRaises(ValueError):

            StoppingPolicy(
                min_tasks=20,
                max_tasks=10
            )

        with self.assertRaises(ValueError):

            StoppingPolicy(
                target_posterior_sd=0
            )

    def test_02_minimum_tasks_protection(self):

        policy = StoppingPolicy()

        decision = policy.evaluate(
            make_snapshot(5, 0.30)
        )

        self.assertFalse(decision["stop"])

    def test_03_precision_stopping(self):

        policy = StoppingPolicy()

        decision = policy.evaluate(
            make_snapshot(15, 0.45)
        )

        self.assertTrue(decision["stop"])

        self.assertEqual(
            decision["reason"],
            "precision_target_reached"
        )

    def test_04_continue_when_uncertain(self):

        policy = StoppingPolicy()

        decision = policy.evaluate(
            make_snapshot(15, 0.60)
        )

        self.assertFalse(decision["stop"])

    def test_05_maximum_task_stopping(self):

        policy = StoppingPolicy()

        decision = policy.evaluate(
            make_snapshot(30, 0.60)
        )

        self.assertTrue(decision["stop"])

        self.assertEqual(
            decision["reason"],
            "maximum_tasks_reached"
        )

    def test_06_item_pool_exhaustion(self):

        policy = StoppingPolicy()

        decision = policy.evaluate(
            make_snapshot(
                5, 0.60, "exhausted"
            )
        )

        self.assertTrue(decision["stop"])

        self.assertFalse(
            decision["minimum_tasks_met"]
        )

        self.assertEqual(
            decision["reason"],
            "item_pool_exhausted"
        )

    def test_07_pending_task_protection(self):

        policy = StoppingPolicy()

        decision = policy.evaluate(
            make_snapshot(
                15, 0.30, "awaiting_response"
            )
        )

        self.assertFalse(decision["stop"])

        self.assertEqual(
            decision["reason"],
            "awaiting_response"
        )

    def test_08_automatic_precision_stopping(self):

        controller = AdaptiveController(
            make_items(),
            policy=StoppingPolicy(
                min_tasks=1,
                max_tasks=5,
                target_posterior_sd=0.95
            )
        )

        task = controller.request_task()

        result = controller.record_response(
            task["task_id"],
            1
        )

        self.assertTrue(controller.stopped)

        self.assertEqual(
            result["stopping_decision"]["reason"],
            "precision_target_reached"
        )

        self.assertIsNone(
            controller.request_task()
        )

    def test_09_automatic_budget_enforcement(self):

        controller = AdaptiveController(
            make_items(),
            policy=StoppingPolicy(
                min_tasks=1,
                max_tasks=2,
                target_posterior_sd=0.01
            )
        )

        for response in [1, 0]:

            task = controller.request_task()

            controller.record_response(
                task["task_id"],
                response
            )

        self.assertTrue(controller.stopped)

        snapshot = controller.snapshot()

        self.assertEqual(
            snapshot["session"]["total_responses"],
            2
        )

        self.assertEqual(
            snapshot["stopping_decision"]["reason"],
            "maximum_tasks_reached"
        )

        self.assertIsNone(
            controller.request_task()
        )

    def test_10_automatic_pool_exhaustion(self):

        controller = AdaptiveController(
            make_items(count=1),
            policy=StoppingPolicy(
                min_tasks=3,
                max_tasks=5,
                target_posterior_sd=0.01
            )
        )

        task = controller.request_task()

        controller.record_response(
            task["task_id"],
            1
        )

        self.assertIsNone(
            controller.request_task()
        )

        self.assertTrue(controller.stopped)

        self.assertEqual(
            controller.snapshot()[
                "stopping_decision"
            ]["reason"],
            "item_pool_exhausted"
        )


if __name__ == "__main__":

    print("=" * 60)
    print("AGENT IQ - ADAPTIVE STOPPING TEST")
    print("=" * 60)

    unittest.main(verbosity=2)