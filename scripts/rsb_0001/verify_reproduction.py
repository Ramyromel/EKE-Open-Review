import hashlib
import json
import subprocess
import sys
from pathlib import Path

EXPECTED = {
    "Q01": {"entity": "LUXIONEX", "relation_type": "IS_CHILD_OF"},
    "Q02": {"entities": ["SULAI"]},
    "Q03": {"entity": "SULAI", "relation_type": "IS_PART_OF"},
    "Q04": False,
    "Q05": "RELATED_TO",
    "Q06": True,
    "Q07": "CANONICAL_ARCHITECTURE",
    "Q08": 1.0,
    "Q09": False,
    "Q10": "GOVERNANCE_SYSTEM",
}

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "04_EVIDENCE_PACKAGE" / "RSB-0001"
TARGET = PACKAGE / "RSB-0001.md"
METADATA = PACKAGE / "metadata.json"
PYTHON_RUNNER = ROOT / "scripts" / "rsb_0001" / "python_runtime_a.py"
NODE_RUNNER = ROOT / "scripts" / "rsb_0001" / "node_runtime_b.js"


def run(command):
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def verify_artifact_integrity():
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    expected_path = TARGET.relative_to(ROOT).as_posix()
    if metadata.get("artifact_path") != expected_path:
        raise ValueError("RSB-0001 metadata artifact_path does not match the controlled target")

    expected_digest = metadata.get("integrity_sha256")
    if not isinstance(expected_digest, str) or len(expected_digest) != 64:
        raise ValueError("RSB-0001 metadata does not contain a SHA-256 digest")

    actual_digest = hashlib.sha256(TARGET.read_bytes()).hexdigest()
    if actual_digest != expected_digest.lower():
        raise ValueError(
            "RSB-0001 artifact integrity mismatch: "
            f"expected {expected_digest}, observed {actual_digest}"
        )


def main():
    verify_artifact_integrity()

    for runner in (PYTHON_RUNNER, NODE_RUNNER):
        source = runner.read_text(encoding="utf-8")
        assert "expected_answer" not in source
        assert "expected answers" not in source.lower()

    python_result = run([sys.executable, str(PYTHON_RUNNER), str(TARGET)])
    node_result = run(["node", str(NODE_RUNNER), str(TARGET)])

    assert python_result["normative_answer_data_loaded"] is False
    assert node_result["normative_answer_data_loaded"] is False
    assert python_result["queries"] == node_result["queries"]
    assert python_result["queries"] == EXPECTED

    print("RSB-0001 independent reproduction verification: PASS")
    print("artifact SHA-256 integrity: PASS")
    print("python runtime: PASS")
    print("node runtime: PASS")
    print("cross-runtime equality: PASS")
    print("Q01-Q10 expected-answer comparison: PASS")


if __name__ == "__main__":
    main()
