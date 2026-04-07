# PFT - Validator Snapshot Restore Rejoin Drill Pack

Python drill pack for post-failure validator recovery exercises. It compares pre-failure state, snapshot manifest metadata, restored node state, and post-rejoin health checks, then emits a structured report that is handoff-ready for operator dashboards or runbooks.

## Input Contract

### `pre_failure_state.json`

```json
{
  "validator_id": "validator-123",
  "ledger_height": 125004,
  "validator_key_id": "key-prod-01",
  "config_fingerprint": "cfg-a1b2c3",
  "expected_modules": ["application.db", "consensus.db", "state-sync"]
}
```

### `snapshot_manifest.json`

```json
{
  "snapshot_id": "snapshot-001",
  "snapshot_hash": "hash-001",
  "created_at": "2026-04-07T09:00:00Z",
  "required_artifacts": [
    { "name": "application.db" },
    { "name": "consensus.db" },
    { "name": "state-sync" }
  ]
}
```

### `restored_node_state.json`

```json
{
  "restored_snapshot_hash": "hash-001",
  "restored_ledger_height": 125004,
  "validator_key_id": "key-prod-01",
  "config_fingerprint": "cfg-a1b2c3",
  "restored_artifacts": ["application.db", "consensus.db", "state-sync"],
  "restored_modules": ["application.db", "consensus.db", "state-sync"]
}
```

### `post_rejoin_checks.json`

```json
{
  "drill_id": "drill-001",
  "sync_lag_blocks": 1,
  "peer_count": 8,
  "consensus_connected": true,
  "app_healthy": true
}
```

## Output Contract

```json
{
  "report_version": "1.0",
  "validator_id": "validator-123",
  "drill_id": "drill-001",
  "overall_status": "pass",
  "overall_reason_codes": [],
  "summary": "Drill passed end to end from snapshot restore through rejoin readiness.",
  "checks": [
    {
      "check": "snapshot_integrity",
      "status": "pass",
      "reason_codes": [],
      "summary": "Snapshot integrity passed with matching hash and all required artifacts present.",
      "details": {
        "manifest_hash": "hash-001",
        "restored_hash": "hash-001",
        "missing_artifacts": []
      }
    }
  ]
}
```

### Check Status Values

- `pass`
- `warn`
- `fail`

### Reason Codes

- `SNAPSHOT_HASH_MISMATCH`
- `SNAPSHOT_ARTIFACT_MISSING`
- `LEDGER_HEIGHT_INCOMPLETE`
- `RESTORE_MODULE_MISSING`
- `VALIDATOR_KEY_MISMATCH`
- `CONFIG_FINGERPRINT_MISMATCH`
- `SYNC_LAG_STALE`
- `PEER_COUNT_LOW`
- `CONSENSUS_NOT_CONNECTED`
- `APP_HEALTH_UNREADY`

## Decision Rules

- `snapshot_integrity` fails when the restored snapshot hash differs from the manifest or required artifacts are missing.
- `restore_completeness` fails when restored ledger height is below pre-failure height or expected modules are missing.
- `key_config_continuity` fails when validator key or config fingerprint changes across the restore.
- `rejoin_readiness` warns on stale sync or low peers and fails when consensus connectivity or app health is not ready.

## Run The Demo

```bash
python demo.py
```

If running directly from source without installation:

```bash
PYTHONPATH=src python demo.py
```

## Replay Coverage

- `01_successful_recovery`: clean snapshot-to-restore-to-rejoin pass.
- `02_restore_failure`: restore failure caused by manifest mismatch and missing restored state.
- `03_rejoin_hold`: successful restore held from rejoin because sync lag and peer count are not ready.

## Consumption Notes

Dashboards can consume each report as a compact drill status object and surface per-check summaries plus reason codes. Operator runbooks can key off `overall_status` for pass, hold, or failure routing, then inspect `checks` for targeted remediation steps before approving validator rejoin.
