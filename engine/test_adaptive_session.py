import unittest

from engine.adaptive_session import AdaptiveSession


def make_item(
    task_id,
    difficulty,
    capability="bug_localization"
):

    return {
        "task_id": task_id,
        "difficulty": "medium",
        "capabilities": [capability],
        "irt_parameters": {
            "a": 1.0,
            "b": difficulty
        }
    }


class TestAdaptiveSession(unittest.TestCase):

    def setUp(self):

        self.items = [
            make_item("task-1", -1),
            make_item("task-2", 0),
            make_item("task-3", 1),
            make_item(
                "task-4",
                2,
                "multi_file_coordination"
            )
        ]

    def test_01_initial_session_state(self):

        session = AdaptiveSession(self.items)

        snapshot = session.snapshot()

        self.assertEqual(
            snapshot["status"], "active"
        )

        self.assertEqual(
            snapshot["current_theta"], 0.0
        )

        self.assertEqual(
            snapshot["posterior_sd"], 1.0
        )

        self.assertEqual(
            snapshot["total_responses"], 0
        )

    def test_02_task_selection(self):

        session = AdaptiveSession(self.items)

        task = session.request_task()

        self.assertEqual(
            task["task_id"],
            "task-2"
        )

        self.assertEqual(
            session.status,
            "awaiting_response"
        )

    def test_03_pending_task_protection(self):

        session = AdaptiveSession(self.items)

        session.request_task()

        with self.assertRaises(RuntimeError):

            session.request_task()

    def test_04_correct_response_update(self):

        session = AdaptiveSession(self.items)

        task = session.request_task()

        session.record_response(
            task["task_id"], 1
        )

        self.assertGreater(
            session.current_theta, 0
        )

        self.assertLess(
            session.posterior_sd, 1
        )

    def test_05_incorrect_response_update(self):

        session = AdaptiveSession(self.items)

        task = session.request_task()

        session.record_response(
            task["task_id"], 0
        )

        self.assertLess(
            session.current_theta, 0
        )

    def test_06_invalid_response_protection(self):

        session = AdaptiveSession(self.items)

        task = session.request_task()

        before = session.snapshot()

        with self.assertRaises(ValueError):

            session.record_response(
                task["task_id"], 2
            )

        with self.assertRaises(ValueError):

            session.record_response(
                "incorrect-task", 1
            )

        self.assertEqual(
            before,
            session.snapshot()
        )

    def test_07_task_repetition_prevention(self):

        session = AdaptiveSession(self.items)

        first = session.request_task()

        session.record_response(
            first["task_id"], 1
        )

        second = session.request_task()

        self.assertNotEqual(
            first["task_id"],
            second["task_id"]
        )

    def test_08_capability_restriction(self):

        session = AdaptiveSession(
            self.items,
            target_capability=(
                "multi_file_coordination"
            )
        )

        task = session.request_task()

        self.assertEqual(
            task["task_id"],
            "task-4"
        )

        session.record_response(
            task["task_id"], 1
        )

        self.assertIsNone(
            session.request_task()
        )

        self.assertEqual(
            session.status,
            "exhausted"
        )

    def test_09_session_closure(self):

        session = AdaptiveSession(self.items)

        task = session.request_task()

        with self.assertRaises(RuntimeError):

            session.close()

        session.record_response(
            task["task_id"], 1
        )

        session.close()

        self.assertEqual(
            session.status,
            "closed"
        )

        with self.assertRaises(RuntimeError):

            session.request_task()

    def test_10_history_and_response_accounting(self):

        session = AdaptiveSession(self.items)

        for response in [1, 0, 1]:

            task = session.request_task()

            session.record_response(
                task["task_id"],
                response
            )

        snapshot = session.snapshot()

        self.assertEqual(
            snapshot["total_responses"], 3
        )

        self.assertEqual(
            snapshot["correct_responses"], 2
        )

        self.assertEqual(
            snapshot["incorrect_responses"], 1
        )

        self.assertEqual(
            len(snapshot["history"]), 3
        )

        self.assertEqual(
            len(session.answered_task_ids), 3
        )

        # Verify snapshots cannot modify the session.
        snapshot["history"].clear()

        self.assertEqual(
            len(session.snapshot()["history"]),
            3
        )


if __name__ == "__main__":

    print("=" * 60)
    print("AGENT IQ - ADAPTIVE SESSION TEST")
    print("=" * 60)

    unittest.main(verbosity=2)