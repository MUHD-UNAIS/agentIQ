import json


PYTEST_RUNNER = r"""
import json
import os
import sys
from pathlib import Path

import pytest


class ResultCollector:

    def __init__(self):

        self.reports = {}
        self.collected = []
        self.collection_errors = []

    def pytest_collection_finish(self, session):

        self.collected = [
            item.nodeid for item in session.items
        ]

    def pytest_collectreport(self, report):

        if report.failed:

            self.collection_errors.append(
                str(report.longrepr)[:2000]
            )

    def pytest_runtest_logreport(self, report):

        entry = self.reports.setdefault(
            report.nodeid,
            []
        )

        entry.append({

            "phase": report.when,

            "outcome": report.outcome,

            "duration_seconds": round(
                report.duration, 6
            ),

            "expected_failure": hasattr(
                report, "wasxfail"
            ),

            "details": (
                str(report.longrepr)[:2000]
                if report.failed or report.skipped
                else None
            )
        })


for directory in [
    "/tmp/.pytest_cache",
    "/tmp/.hypothesis",
    "/tmp/.cache",
    "/tmp/.config"
]:

    Path(directory).mkdir(
        parents=True,
        exist_ok=True
    )

os.environ.pop("PYTEST_ADDOPTS", None)

collector = ResultCollector()

exit_code = int(pytest.main(

    [
        "-q",
        "--tb=short",
        "--rootdir=/workspace/repo",
        "-o", "addopts=",
        "-o", "cache_dir=/tmp/.pytest_cache",
        *sys.argv[1:]
    ],

    plugins=[collector]

))

payload = {

    "exit_code": exit_code,

    "collected": collector.collected,

    "reports": collector.reports,

    "collection_errors": collector.collection_errors
}

print(
    "\nAGENTIQ_TEST_RESULT="
    + json.dumps(payload),
    flush=True
)

sys.exit(exit_code)
"""


class TestExecutor:

    RESULT_PREFIX = "AGENTIQ_TEST_RESULT="

    @staticmethod
    def classify_test(phases):

        if not phases:

            return "missing"

        phase_map = {
            item["phase"]: item
            for item in phases
        }

        if len(phase_map) != len(phases):

            return "error"

        for name in ("setup", "teardown"):

            phase = phase_map.get(name)

            if phase and phase["outcome"] == "failed":

                return "error"

        if any(
            item["expected_failure"]
            for item in phases
        ):

            return "expected_failure"

        if any(
            item["outcome"] == "skipped"
            for item in phases
        ):

            return "skipped"

        if set(phase_map) != {
            "setup", "call", "teardown"
        }:

            return "error"

        if (
            phase_map["setup"]["outcome"] != "passed"
            or phase_map["teardown"]["outcome"] != "passed"
        ):

            return "error"

        outcome = phase_map["call"]["outcome"]

        if outcome in ("passed", "failed"):

            return outcome

        return "error"

    def execute(self, workspace, test_ids):

        if not workspace.prepared:

            raise RuntimeError(
                "Workspace must be prepared"
            )

        if (
            not isinstance(test_ids, list)
            or not test_ids
            or not all(
                isinstance(item, str)
                and item.strip()
                and not item.startswith("-")
                for item in test_ids
            )
        ):

            raise ValueError(
                "Valid test identifiers required"
            )

        if len(test_ids) != len(set(test_ids)):

            raise ValueError(
                "Duplicate test identifiers"
            )

        print(
            "Requested tests:",
            len(test_ids)
        )

        execution = workspace.execute([

            workspace.PYTHON,

            "-c",

            PYTEST_RUNNER,

            *test_ids
        ])

        output = execution["output"]

        if execution["status"] not in (
            "completed",
            "failed"
        ):

            raise RuntimeError(
                "Test execution interrupted: "
                + execution["status"]
                + "\n"
                + output
            )

        result_lines = [

            line[len(self.RESULT_PREFIX):]

            for line in output.splitlines()

            if line.startswith(
                self.RESULT_PREFIX
            )
        ]

        if len(result_lines) != 1:

            raise RuntimeError(
                "Structured Pytest result missing "
                "or duplicated:\n" + output
            )

        payload = json.loads(
            result_lines[0]
        )

        if (
            payload["exit_code"]
            != execution["exit_code"]
        ):

            raise RuntimeError(
                "Pytest exit code mismatch"
            )

        reports = payload["reports"]

        results = []

        for test_id in test_ids:

            phases = reports.get(
                test_id, []
            )

            results.append({

                "test_id": test_id,

                "status": self.classify_test(
                    phases
                ),

                "duration_seconds": round(
                    sum(
                        item["duration_seconds"]
                        for item in phases
                    ),
                    6
                ),

                "phases": phases
            })

        counts = {

            status: sum(
                item["status"] == status
                for item in results
            )

            for status in [

                "passed",

                "failed",

                "skipped",

                "error",

                "missing",

                "expected_failure"
            ]
        }

        collected = payload["collected"]

        collection_matches = (

            set(collected) == set(test_ids)

            and len(collected) == len(test_ids)
        )

        expected_exit_code = (
            1 if counts["failed"] else 0
        )

        conclusive = (

            payload["exit_code"]
            == expected_exit_code

            and collection_matches

            and set(reports) == set(test_ids)

            and not payload["collection_errors"]

            and (
                counts["passed"]
                + counts["failed"]
                == len(test_ids)
            )
        )

        return {

            "status": (
                "completed"
                if conclusive
                else "inconclusive"
            ),

            "pytest_exit_code":
                payload["exit_code"],

            "requested_tests":
                len(test_ids),

            "collected_tests":
                len(collected),

            "collection_matches":
                collection_matches,

            "counts": counts,

            "results": results,

            "collection_errors":
                payload["collection_errors"],

            "duration_seconds":
                execution["duration_seconds"],

            "output": "\n".join(
                line
                for line in output.splitlines()
                if not line.startswith(
                    self.RESULT_PREFIX
                )
            )
        }

    def execute_benchmark(
        self,
        workspace,
        grading_input
    ):

        grading = grading_input.task.grading

        test_ids = [

            *grading.fail_to_pass,

            *grading.pass_to_pass
        ]

        result = self.execute(
            workspace,
            test_ids
        )

        fail_to_pass = set(
            grading.fail_to_pass
        )

        for item in result["results"]:

            item["group"] = (

                "FAIL_TO_PASS"

                if item["test_id"] in fail_to_pass

                else "PASS_TO_PASS"
            )

        return result