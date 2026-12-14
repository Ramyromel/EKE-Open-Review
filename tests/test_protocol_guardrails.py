import copy
import json
from pathlib import Path

import jsonschema
import pytest


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_SCHEMA = json.loads(
    (ROOT / "schemas" / "evidence.schema.json").read_text(encoding="utf-8")
)
VERIFICATION_SCHEMA = json.loads(
    (ROOT / "schemas" / "independent_verification.schema.json").read_text(encoding="utf-8")
)
VALID_VERIFICATION = json.loads(
    (ROOT / "12_INDEPENDENT_VERIFICATION" / "fixtures" / "valid_independent_verification.json").read_text(encoding="utf-8")
)


def test_all_modified_schemas_are_valid():
    jsonschema.Draft202012Validator.check_schema(EVIDENCE_SCHEMA)
    jsonschema.Draft202012Validator.check_schema(VERIFICATION_SCHEMA)


def test_declared_evidence_does_not_claim_integrity():
    record = {
        "evidence_id": "EKE-EV-2026-001",
        "source_class": "DOCUMENT",
        "status": "DECLARED",
        "review_id": "EKE-IR-2026-001",
    }
    jsonschema.validate(record, EVIDENCE_SCHEMA)


@pytest.mark.parametrize("status", ["INTEGRITY_CHECKED", "REVIEWED", "REPRODUCED", "CHALLENGED"])
def test_integrity_dependent_evidence_states_require_integrity_record(status):
    record = {
        "evidence_id": "EKE-EV-2026-001",
        "source_class": "DOCUMENT",
        "status": status,
        "review_id": "EKE-IR-2026-001",
    }
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(record, EVIDENCE_SCHEMA)


def test_integrity_record_requires_sha256_digest_and_provenance():
    record = {
        "evidence_id": "EKE-EV-2026-001",
        "source_class": "DOCUMENT",
        "status": "INTEGRITY_CHECKED",
        "review_id": "EKE-IR-2026-001",
        "integrity": {
            "algorithm": "SHA-256",
            "digest": "a" * 64,
            "subject_reference": "repo:path/to/artifact",
            "checked_at": "2026-12-14T12:00:00Z",
            "checked_by": "reviewer:EKE-RV-2026-001",
        },
    }
    jsonschema.validate(record, EVIDENCE_SCHEMA)


def test_invalid_integrity_digest_is_rejected():
    record = {
        "evidence_id": "EKE-EV-2026-001",
        "source_class": "DOCUMENT",
        "status": "INTEGRITY_CHECKED",
        "review_id": "EKE-IR-2026-001",
        "integrity": {
            "algorithm": "SHA-256",
            "digest": "not-a-digest",
            "subject_reference": "repo:path/to/artifact",
            "checked_at": "2026-12-14T12:00:00Z",
            "checked_by": "reviewer:EKE-RV-2026-001",
        },
    }
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(record, EVIDENCE_SCHEMA)


def test_pass_requires_determined_status_and_satisfied_independence():
    record = copy.deepcopy(VALID_VERIFICATION)
    record["outcome"] = "PASS"
    record["status"] = "DETERMINED"
    record["independence"]["status"] = "DECLARED"
    record["independence"]["conflict_of_interest"] = "NONE_DECLARED"

    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(record, VERIFICATION_SCHEMA)


def test_pass_requires_reproduction_or_explicit_non_applicability():
    record = copy.deepcopy(VALID_VERIFICATION)
    record["outcome"] = "PASS"
    record["status"] = "DETERMINED"
    record["independence"]["status"] = "SATISFIED"
    record["independence"]["conflict_of_interest"] = "NONE_DECLARED"
    record["reproduction"]["status"] = "NOT_PERFORMED"

    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(record, VERIFICATION_SCHEMA)


def test_reproduced_status_requires_artifact_and_result_references():
    record = copy.deepcopy(VALID_VERIFICATION)
    record["reproduction"] = {"status": "REPRODUCED"}

    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(record, VERIFICATION_SCHEMA)


def test_multi_implementation_pass_requires_two_references_and_comparison():
    record = copy.deepcopy(VALID_VERIFICATION)
    record["multi_implementation"] = {
        "status": "SATISFIED",
        "implementation_references": ["implementation:A"],
        "comparison_result": "equal",
    }

    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(record, VERIFICATION_SCHEMA)


def test_invalid_determination_timestamp_is_rejected_by_format_checker():
    record = copy.deepcopy(VALID_VERIFICATION)
    record["determination"]["timestamp"] = "2026-99-99T99:99:99Z"

    validator = jsonschema.Draft202012Validator(
        VERIFICATION_SCHEMA,
        format_checker=jsonschema.FormatChecker(),
    )
    assert list(validator.iter_errors(record))

def test_audit_registry_and_certificate_timestamps_use_date_time_format():
    schema_paths = {
        "audit_log": ROOT / "schemas" / "audit_log.schema.json",
        "review_registry": ROOT / "schemas" / "review_registry.schema.json",
        "review_certificate": ROOT / "schemas" / "review_certificate.schema.json",
    }
    schemas = {
        name: json.loads(path.read_text(encoding="utf-8"))
        for name, path in schema_paths.items()
    }

    assert schemas["audit_log"]["properties"]["event_timestamp"]["format"] == "date-time"
    assert schemas["review_registry"]["properties"]["effective_timestamp"]["format"] == "date-time"
    assert schemas["review_registry"]["properties"]["state_change_timestamp"]["format"] == "date-time"
    assert schemas["review_certificate"]["properties"]["issuance"]["properties"]["timestamp"]["format"] == "date-time"
    assert schemas["review_certificate"]["properties"]["reviewer_attestation"]["properties"]["attestation_timestamp"]["format"] == "date-time"

def test_sha256_digest_with_trailing_newline_is_rejected():
    record = {
        "evidence_id": "EKE-EV-2026-001",
        "source_class": "DOCUMENT",
        "status": "INTEGRITY_CHECKED",
        "review_id": "EKE-IR-2026-001",
        "integrity": {
            "algorithm": "SHA-256",
            "digest": ("a" * 64) + "\\n",
            "subject_reference": "repo:path/to/artifact",
            "checked_at": "2026-12-14T12:00:00Z",
            "checked_by": "reviewer:EKE-RV-2026-001",
        },
    }
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(record, EVIDENCE_SCHEMA)


@pytest.mark.parametrize("status", ["FAILED", "NOT_PERFORMED"])
def test_pass_rejects_failed_or_unperformed_multi_implementation(status):
    record = copy.deepcopy(VALID_VERIFICATION)
    record["outcome"] = "PASS"
    record["status"] = "DETERMINED"
    record["independence"]["status"] = "SATISFIED"
    record["independence"]["conflict_of_interest"] = "NONE_DECLARED"
    record["reproduction"]["status"] = "REPRODUCED"
    record["multi_implementation"]["status"] = status

    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(record, VERIFICATION_SCHEMA)


def test_multi_implementation_references_must_be_distinct():
    record = copy.deepcopy(VALID_VERIFICATION)
    record["multi_implementation"] = {
        "status": "SATISFIED",
        "implementation_references": ["implementation:A", "implementation:A"],
        "comparison_result": "equal",
    }

    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(record, VERIFICATION_SCHEMA)
