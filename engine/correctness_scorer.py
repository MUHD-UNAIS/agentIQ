
class CorrectnessScorer:

    @staticmethod
    def validate_report(report, expected_mode):

        if report["mode"] != expected_mode:

            raise ValueError(
                f"Expected {expected_mode} report"
            )

        if not report["cleanup_success"]:

            raise ValueError(
                "Grading cleanup was unsuccessful"
            )

        execution = report["test_execution"]

        results = execution["results"]

        test_ids = [
            item["test_id"]
            for item in results
        ]

        if len(test_ids) != len(set(test_ids)):

            raise ValueError(
                "Duplicate test results"
            )

        if len(results) != execution["requested_tests"]:

            raise ValueError(
                "Incomplete test result inventory"
            )

        for item in results:

            if item["group"] not in (
                "FAIL_TO_PASS",
                "PASS_TO_PASS"
            ):

                raise ValueError(
                    "Invalid benchmark test group"
                )

        return results


    @staticmethod
    def get_test_groups(results):

        return {
            item["test_id"]: item["group"]
            for item in results
        }


    @staticmethod
    def summarize(results, group):

        selected = [
            item
            for item in results
            if item["group"] == group
        ]

        return {
            "total": len(selected),

            "passed": sum(
                item["status"] == "passed"
                for item in selected
            ),

            "failed": sum(
                item["status"] == "failed"
                for item in selected
            )
        }


    @staticmethod
    def rate(numerator, denominator):

        if denominator == 0:
            return None

        return round(
            numerator / denominator,
            6
        )


    def score(self, baseline, reference, agent):

        baseline_results = self.validate_report(
            baseline,
            "baseline"
        )

        reference_results = self.validate_report(
            reference,
            "reference"
        )

        agent_results = self.validate_report(
            agent,
            "agent"
        )

        # Verify that all experiments refer to
        # the same task and evaluation.

        for report in (reference, agent):

            for field in (
                "task_id",
                "run_id",
                "input_hashes"
            ):

                if report[field] != baseline[field]:

                    raise ValueError(
                        f"Experiment mismatch: {field}"
                    )

            for field in (
                "image_id",
                "reviewed_source_commit",
                "reviewed_source_tree",
                "resource_config"
            ):

                if (
                    report["environment"][field]
                    != baseline["environment"][field]
                ):

                    raise ValueError(
                        f"Environment mismatch: {field}"
                    )

            if (
                report["patch_preparation"]["test_sha256"]
                != baseline["patch_preparation"]["test_sha256"]
            ):

                raise ValueError(
                    "Benchmark test hash mismatch"
                )

        # Verify identical test inventories.

        expected_groups = self.get_test_groups(
            baseline_results
        )

        if (
            self.get_test_groups(reference_results)
            != expected_groups

            or self.get_test_groups(agent_results)
            != expected_groups
        ):

            raise ValueError(
                "Benchmark test inventory mismatch"
            )

        # Verify expected baseline behavior.

        if baseline["test_execution"]["status"] != "completed":

            raise ValueError(
                "Baseline evaluation is inconclusive"
            )

        for item in baseline_results:

            expected = (
                "failed"
                if item["group"] == "FAIL_TO_PASS"
                else "passed"
            )

            if item["status"] != expected:

                raise ValueError(
                    "Baseline behavior is invalid"
                )

        # Verify that the reference solution works.

        if (
            reference["test_execution"]["status"]
            != "completed"

            or not all(
                item["status"] == "passed"
                for item in reference_results
            )
        ):

            raise ValueError(
                "Reference solution validation failed"
            )

        # Do not assign a correctness score
        # to an inconclusive evaluation.

        if (
            agent["test_execution"]["status"]
            != "completed"

            or not all(
                item["status"] in ("passed", "failed")
                for item in agent_results
            )
        ):

            return {
                "task_id": agent["task_id"],
                "run_id": agent["run_id"],
                "status": "inconclusive",
                "resolved": None,
                "binary_correctness": None,
                "metrics": None
            }

        fail_to_pass = self.summarize(
            agent_results,
            "FAIL_TO_PASS"
        )

        pass_to_pass = self.summarize(
            agent_results,
            "PASS_TO_PASS"
        )

        if fail_to_pass["total"] == 0:

            raise ValueError(
                "No bug-fix tests available"
            )

        total_tests = len(agent_results)

        total_passed = sum(
            item["status"] == "passed"
            for item in agent_results
        )

        baseline_passed = sum(
            item["status"] == "passed"
            for item in baseline_results
        )

        resolved = total_passed == total_tests

        metrics = {

            "bug_fix_success_rate": self.rate(
                fail_to_pass["passed"],
                fail_to_pass["total"]
            ),

            "regression_preservation_rate": self.rate(
                pass_to_pass["passed"],
                pass_to_pass["total"]
            ),

            "regression_failure_rate": self.rate(
                pass_to_pass["failed"],
                pass_to_pass["total"]
            ),

            "overall_test_pass_rate": self.rate(
                total_passed,
                total_tests
            ),

            "baseline_test_pass_rate": self.rate(
                baseline_passed,
                total_tests
            ),

            "improvement_over_baseline": self.rate(
                total_passed - baseline_passed,
                total_tests
            )
        }

        return {

            "task_id": agent["task_id"],

            "run_id": agent["run_id"],

            "status": "graded",

            "baseline_experiment_id":
                baseline["experiment_id"],

            "reference_experiment_id":
                reference["experiment_id"],

            "agent_experiment_id":
                agent["experiment_id"],

            "fail_to_pass": fail_to_pass,

            "pass_to_pass": pass_to_pass,

            "total_tests": total_tests,

            "total_passed": total_passed,

            "total_failed":
                total_tests - total_passed,

            "metrics": metrics,

            "resolved": resolved,

            "binary_correctness": int(resolved),

            "capability_scores": None
        }
