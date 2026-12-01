"""Compare per-test outcomes between a baseline and a candidate run."""

from dataclasses import asdict, dataclass, field


@dataclass
class ComparisonResult:
    regressions: list
    recovered: list
    unchanged_passed: list
    unchanged_failed: list
    new_tests: list
    removed_tests: list
    # Tests that passed in the baseline but are skipped in the candidate.
    newly_skipped: list = field(default_factory=list)
    # Test modules that fail to import/collect in the candidate only.
    collection_errors: list = field(default_factory=list)

    @property
    def regression_count(self):
        return len(self.regressions)

    @property
    def recovered_count(self):
        return len(self.recovered)

    @property
    def has_regressions(self):
        return self.regression_count > 0 or len(self.collection_errors) > 0

    def to_dict(self):
        return asdict(self)


class ResultComparator:
    VALID_STATUSES = {
        "passed",
        "failed",
        "skipped",
        "error",
    }

    def compare(self, baseline, candidate):
        self._validate(baseline, "baseline")
        self._validate(candidate, "candidate")

        baseline_ids = set(baseline)
        candidate_ids = set(candidate)

        common_ids = baseline_ids & candidate_ids

        regressions = []
        recovered = []
        unchanged_passed = []
        unchanged_failed = []
        newly_skipped = []

        for test_id in sorted(common_ids):
            old = baseline[test_id]
            new = candidate[test_id]

            if old == "passed" and new in {"failed", "error"}:
                regressions.append(test_id)

            elif old in {"failed", "error"} and new == "passed":
                recovered.append(test_id)

            elif old == "passed" and new == "passed":
                unchanged_passed.append(test_id)

            elif old in {"failed", "error"} and new in {"failed", "error"}:
                unchanged_failed.append(test_id)

            elif old == "passed" and new == "skipped":
                newly_skipped.append(test_id)

        new_tests = sorted(candidate_ids - baseline_ids)
        removed_tests = sorted(baseline_ids - candidate_ids)

        # A module that cannot be imported shows up in pytest's JUnit output as
        # a single "error" entry with no "::" in its ID, while all of its tests
        # disappear. Report those tests as regressions instead of "removed".
        collection_errors = [
            test_id
            for test_id in new_tests
            if candidate[test_id] == "error" and "::" not in test_id
        ]

        if collection_errors:
            broken = []

            for test_id in removed_tests:
                module = self._owning_module(test_id, collection_errors)

                if module is not None and baseline[test_id] == "passed":
                    regressions.append(test_id)
                    broken.append(test_id)

            removed_tests = [t for t in removed_tests if t not in set(broken)]
            new_tests = [t for t in new_tests if t not in set(collection_errors)]
            regressions.sort()

        return ComparisonResult(
            regressions=regressions,
            recovered=recovered,
            unchanged_passed=unchanged_passed,
            unchanged_failed=unchanged_failed,
            new_tests=new_tests,
            removed_tests=removed_tests,
            newly_skipped=newly_skipped,
            collection_errors=collection_errors,
        )

    @staticmethod
    def _owning_module(test_id, modules):
        """Return the broken module that contains test_id, if any."""
        for module in modules:
            if test_id.startswith((f"{module}::", f"{module}.")):
                return module

        return None

    def _validate(self, results, label):
        if not isinstance(results, dict):
            raise TypeError(f"{label} results must be a dictionary")

        for test_id, status in results.items():
            if not isinstance(test_id, str) or not test_id.strip():
                raise ValueError("Test IDs must be non-empty strings")

            if status not in self.VALID_STATUSES:
                raise ValueError(f"Invalid status for {test_id}: {status}")
