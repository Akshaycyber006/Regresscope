"""Identify dependency changes associated with test regressions."""

from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version


class RegressionAttributor:
    def compare_dependencies(self, baseline, candidate):
        """Return packages added, removed, upgraded, or downgraded."""
        baseline = self._normalize_snapshot(baseline)
        candidate = self._normalize_snapshot(candidate)

        changes = []

        for name in sorted(set(baseline) | set(candidate)):
            old = baseline.get(name)
            new = candidate.get(name)

            if old is None:
                changes.append(
                    {
                        "package": name,
                        "change": "added",
                        "baseline_version": None,
                        "candidate_version": new,
                    }
                )
            elif new is None:
                changes.append(
                    {
                        "package": name,
                        "change": "removed",
                        "baseline_version": old,
                        "candidate_version": None,
                    }
                )
            elif old != new:
                changes.append(
                    {
                        "package": name,
                        "change": self._version_change(old, new),
                        "baseline_version": old,
                        "candidate_version": new,
                    }
                )

        return changes

    def attribute(self, comparison, baseline, candidate):
        """Associate regressions with dependency changes.

        This reports possible contributors, not proven causes.
        """
        if not isinstance(comparison, dict):
            raise TypeError("Comparison must be a dictionary")

        regressions = comparison.get("regressions")

        if not isinstance(regressions, list):
            raise ValueError("Comparison must contain a regressions list")

        if any(
            not isinstance(test_id, str) or not test_id.strip()
            for test_id in regressions
        ):
            raise ValueError("Regression test IDs must be non-empty strings")

        changes = self.compare_dependencies(baseline, candidate)

        findings = []

        for test_id in sorted(set(regressions)):
            findings.append(
                {
                    "test": test_id,
                    "status": "unconfirmed",
                    "possible_contributors": changes.copy(),
                    "evidence": [
                        "The dependency environment changed between baseline "
                        "and candidate runs."
                    ]
                    if changes
                    else ["No dependency version changes were found."],
                    "counter_evidence": [
                        "No controlled package-by-package experiment has "
                        "confirmed causation."
                    ],
                }
            )

        return {
            "dependency_changes": changes,
            "regression_findings": findings,
            "causation_established": False,
        }

    @staticmethod
    def _normalize_snapshot(snapshot):
        if not isinstance(snapshot, dict):
            raise TypeError("Dependency snapshot must be a dictionary")

        normalized = {}

        for name, details in snapshot.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError("Dependency names must be non-empty strings")

            if not isinstance(details, dict):
                raise ValueError(f"Invalid snapshot entry for {name}")

            version = details.get("version")

            if not isinstance(version, str) or not version.strip():
                raise ValueError(f"Missing version for dependency {name}")

            normalized[canonicalize_name(name)] = version

        return normalized

    @staticmethod
    def _version_change(old, new):
        try:
            old_version = Version(old)
            new_version = Version(new)
        except InvalidVersion:
            return "changed"

        if new_version > old_version:
            return "upgraded"

        if new_version < old_version:
            return "downgraded"

        return "changed"
