from __future__ import annotations

import json
from pathlib import Path
from typing import Any


STATUS_PRIORITY = {
    "pass": 0,
    "warn": 1,
    "fail": 2,
}


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _section_result(name: str, status: str, reason_codes: list[str], summary: str, details: dict[str, Any]) -> dict[str, Any]:
    return {
        "check": name,
        "status": status,
        "reason_codes": reason_codes,
        "summary": summary,
        "details": details,
    }


def _snapshot_integrity(snapshot_manifest: dict[str, Any], restored_node_state: dict[str, Any]) -> dict[str, Any]:
    manifest_hash = snapshot_manifest.get("snapshot_hash")
    restored_hash = restored_node_state.get("restored_snapshot_hash")
    missing_artifacts = [
        artifact["name"]
        for artifact in snapshot_manifest.get("required_artifacts", [])
        if artifact["name"] not in restored_node_state.get("restored_artifacts", [])
    ]

    reason_codes: list[str] = []
    if manifest_hash != restored_hash:
        reason_codes.append("SNAPSHOT_HASH_MISMATCH")
    if missing_artifacts:
        reason_codes.append("SNAPSHOT_ARTIFACT_MISSING")

    if reason_codes:
        status = "fail"
        summary = "Snapshot integrity failed due to hash mismatch or missing artifacts."
    else:
        status = "pass"
        summary = "Snapshot integrity passed with matching hash and all required artifacts present."

    return _section_result(
        "snapshot_integrity",
        status,
        reason_codes,
        summary,
        {
            "manifest_hash": manifest_hash,
            "restored_hash": restored_hash,
            "missing_artifacts": missing_artifacts,
        },
    )


def _restore_completeness(pre_failure_state: dict[str, Any], restored_node_state: dict[str, Any]) -> dict[str, Any]:
    expected_height = int(pre_failure_state.get("ledger_height", 0))
    restored_height = int(restored_node_state.get("restored_ledger_height", 0))
    expected_modules = set(pre_failure_state.get("expected_modules", []))
    restored_modules = set(restored_node_state.get("restored_modules", []))
    missing_modules = sorted(expected_modules - restored_modules)

    reason_codes: list[str] = []
    if restored_height < expected_height:
        reason_codes.append("LEDGER_HEIGHT_INCOMPLETE")
    if missing_modules:
        reason_codes.append("RESTORE_MODULE_MISSING")

    if reason_codes:
        status = "fail"
        summary = "Restore completeness failed because the restored node is missing expected state."
    else:
        status = "pass"
        summary = "Restore completeness passed with expected ledger height and modules present."

    return _section_result(
        "restore_completeness",
        status,
        reason_codes,
        summary,
        {
            "expected_ledger_height": expected_height,
            "restored_ledger_height": restored_height,
            "missing_modules": missing_modules,
        },
    )


def _key_config_continuity(pre_failure_state: dict[str, Any], restored_node_state: dict[str, Any]) -> dict[str, Any]:
    expected_key = pre_failure_state.get("validator_key_id")
    restored_key = restored_node_state.get("validator_key_id")
    expected_config = pre_failure_state.get("config_fingerprint")
    restored_config = restored_node_state.get("config_fingerprint")

    reason_codes: list[str] = []
    if expected_key != restored_key:
        reason_codes.append("VALIDATOR_KEY_MISMATCH")
    if expected_config != restored_config:
        reason_codes.append("CONFIG_FINGERPRINT_MISMATCH")

    if reason_codes:
        status = "fail"
        summary = "Key or config continuity failed because restored identity does not match pre-failure state."
    else:
        status = "pass"
        summary = "Key and config continuity passed with stable validator identity and config fingerprint."

    return _section_result(
        "key_config_continuity",
        status,
        reason_codes,
        summary,
        {
            "expected_validator_key_id": expected_key,
            "restored_validator_key_id": restored_key,
            "expected_config_fingerprint": expected_config,
            "restored_config_fingerprint": restored_config,
        },
    )


def _rejoin_readiness(post_rejoin_checks: dict[str, Any]) -> dict[str, Any]:
    sync_lag = int(post_rejoin_checks.get("sync_lag_blocks", 0))
    peer_count = int(post_rejoin_checks.get("peer_count", 0))
    consensus = bool(post_rejoin_checks.get("consensus_connected", False))
    app_healthy = bool(post_rejoin_checks.get("app_healthy", False))

    reason_codes: list[str] = []
    if sync_lag > 5:
        reason_codes.append("SYNC_LAG_STALE")
    if peer_count < 3:
        reason_codes.append("PEER_COUNT_LOW")
    if not consensus:
        reason_codes.append("CONSENSUS_NOT_CONNECTED")
    if not app_healthy:
        reason_codes.append("APP_HEALTH_UNREADY")

    if any(code in {"CONSENSUS_NOT_CONNECTED", "APP_HEALTH_UNREADY"} for code in reason_codes):
        status = "fail"
        summary = "Rejoin readiness failed because the restored node is not ready to safely rejoin."
    elif reason_codes:
        status = "warn"
        summary = "Rejoin readiness is on hold pending sync or peer recovery."
    else:
        status = "pass"
        summary = "Rejoin readiness passed with healthy sync, peers, and consensus connectivity."

    return _section_result(
        "rejoin_readiness",
        status,
        reason_codes,
        summary,
        {
            "sync_lag_blocks": sync_lag,
            "peer_count": peer_count,
            "consensus_connected": consensus,
            "app_healthy": app_healthy,
        },
    )


def evaluate_drill(
    pre_failure_state: dict[str, Any],
    snapshot_manifest: dict[str, Any],
    restored_node_state: dict[str, Any],
    post_rejoin_checks: dict[str, Any],
) -> dict[str, Any]:
    sections = [
        _snapshot_integrity(snapshot_manifest, restored_node_state),
        _restore_completeness(pre_failure_state, restored_node_state),
        _key_config_continuity(pre_failure_state, restored_node_state),
        _rejoin_readiness(post_rejoin_checks),
    ]

    overall_status = max(sections, key=lambda item: STATUS_PRIORITY[item["status"]])["status"]
    overall_reason_codes = sorted({code for section in sections for code in section["reason_codes"]})

    if overall_status == "pass":
        summary = "Drill passed end to end from snapshot restore through rejoin readiness."
    elif overall_status == "warn":
        summary = "Drill completed with a rejoin hold that operators should clear before rejoining."
    else:
        summary = "Drill failed due to restore or readiness issues that require operator remediation."

    return {
        "report_version": "1.0",
        "validator_id": pre_failure_state.get("validator_id"),
        "drill_id": post_rejoin_checks.get("drill_id"),
        "overall_status": overall_status,
        "overall_reason_codes": overall_reason_codes,
        "summary": summary,
        "checks": sections,
    }


def evaluate_drill_files(
    pre_failure_state_path: Path,
    snapshot_manifest_path: Path,
    restored_node_state_path: Path,
    post_rejoin_checks_path: Path,
) -> dict[str, Any]:
    return evaluate_drill(
        _load_json(pre_failure_state_path),
        _load_json(snapshot_manifest_path),
        _load_json(restored_node_state_path),
        _load_json(post_rejoin_checks_path),
    )
