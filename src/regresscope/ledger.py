"""Structured evidence ledger for Regresscope findings."""

import json
import os
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path


class EvidenceLedger:
    SCHEMA_VERSION = "1.0"

    def __init__(self, run_id=None):
        self.run_id = run_id or str(uuid.uuid4())
        self.created_at = datetime.now(UTC).isoformat()
        self.findings = []

    def add_finding(
        self,
        test_id,
        evidence,
        counter_evidence=None,
        unknowns=None,
        possible_contributors=None,
    ):
        if not isinstance(test_id, str) or not test_id.strip():
            raise ValueError("Test ID must be a non-empty string")

        finding = {
            "finding_id": str(uuid.uuid4()),
            "test_id": test_id,
            "status": "unconfirmed",
            "evidence": self._validate_text_list(evidence, "evidence"),
            "counter_evidence": self._validate_text_list(
                counter_evidence or [], "counter_evidence"
            ),
            "unknowns": self._validate_text_list(unknowns or [], "unknowns"),
            "possible_contributors": self._validate_contributors(
                possible_contributors or []
            ),
        }

        self.findings.append(finding)
        return finding

    def to_dict(self):
        return {
            "schema_version": self.SCHEMA_VERSION,
            "run_id": self.run_id,
            "created_at": self.created_at,
            "finding_count": len(self.findings),
            "findings": self.findings,
        }

    def save(self, destination):
        """Write the ledger atomically to a JSON file."""
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)

        content = json.dumps(self.to_dict(), indent=4)

        temporary_path = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=destination.parent,
                delete=False,
                suffix=".tmp",
            ) as temporary_file:
                temporary_file.write(content)
                temporary_path = Path(temporary_file.name)

            os.replace(temporary_path, destination)

        finally:
            if temporary_path and temporary_path.exists():
                temporary_path.unlink()

        return destination

    @classmethod
    def load(cls, source):
        """Load and validate a previously saved ledger."""
        source = Path(source)

        if not source.is_file():
            raise FileNotFoundError(source)

        try:
            data = json.loads(source.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError("Ledger contains invalid JSON") from exc

        if not isinstance(data, dict):
            raise ValueError("Ledger root must be a JSON object")

        if data.get("schema_version") != cls.SCHEMA_VERSION:
            raise ValueError("Unsupported ledger schema version")

        if not isinstance(data.get("run_id"), str):
            raise ValueError("Ledger run_id is missing or invalid")

        findings = data.get("findings")

        if not isinstance(findings, list):
            raise ValueError("Ledger findings must be a list")

        ledger = cls(run_id=data["run_id"])
        ledger.created_at = data.get("created_at")

        if not isinstance(ledger.created_at, str):
            raise ValueError("Ledger created_at is missing or invalid")

        for finding in findings:
            cls._validate_finding(finding)

        if data.get("finding_count") != len(findings):
            raise ValueError("Ledger finding_count does not match findings")

        ledger.findings = findings
        return ledger

    @staticmethod
    def _validate_text_list(values, label):
        if not isinstance(values, list):
            raise TypeError(f"{label} must be a list")

        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError(f"{label} must contain non-empty strings")

        return list(values)

    @staticmethod
    def _validate_contributors(contributors):
        if not isinstance(contributors, list):
            raise TypeError("possible_contributors must be a list")

        for contributor in contributors:
            if not isinstance(contributor, dict):
                raise ValueError("Each contributor must be an object")

            if not isinstance(contributor.get("package"), str):
                raise ValueError("Contributor package name is required")

        return [dict(item) for item in contributors]

    @classmethod
    def _validate_finding(cls, finding):
        if not isinstance(finding, dict):
            raise ValueError("Each finding must be an object")

        if not isinstance(finding.get("finding_id"), str):
            raise ValueError("Finding ID is missing")

        if not isinstance(finding.get("test_id"), str):
            raise ValueError("Finding test ID is missing")

        if finding.get("status") != "unconfirmed":
            raise ValueError("Unsupported finding status")

        for field in ("evidence", "counter_evidence", "unknowns"):
            cls._validate_text_list(finding.get(field), field)

        cls._validate_contributors(finding.get("possible_contributors"))
