"""Scan pipeline. PREPARING (extract+profile+plan), ANALYZING (detectors + engines),
VERIFYING (Foundry exploit tests), CORRELATING (evidence chains, attack paths, security gaps),
RISK_ASSESSMENT (prioritization), POLICY_EVALUATION (release decision)."""
import logging
import uuid
from types import SimpleNamespace
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models import Scan, ScanStatus as S
from app.findings.store import save_findings
from app.services.analyze import run_analysis
from app.services.prepare import profile_workspace, scan_workspace
from app.services.scan_state import claim_queued_scan, fail_or_dead_letter, transition
from app.services.verify import run_verification
from app.intelligence.correlate import correlate
from app.intelligence.attack_paths import build_attack_paths
from app.intelligence.gaps import find_security_gaps
from app.intelligence.risk import risk_summary
from app.ml.priority_model import prioritize
from app.ai.investigator import investigate
from app.services.policy import evaluate as evaluate_policy
from app.models import Policy
from app.workers.celery_app import celery

logger = logging.getLogger(__name__)

PIPELINE = [S.PREPARING, S.ANALYZING, S.VERIFYING, S.CORRELATING, S.RISK_ASSESSMENT,
            S.POLICY_EVALUATION, S.COMPLETED]


@celery.task(name="scan.run")
def run_scan(scan_id: str) -> str:
    db = SessionLocal()
    settings = get_settings()
    try:
        scan = db.get(Scan, uuid.UUID(scan_id))
        if scan is None:
            return "missing"
        if not claim_queued_scan(db, scan):
            return scan.status.value  # at-least-once delivery: ignore already-processed tasks
        try:
            with scan_workspace(scan.artifact_path, settings) as ws:
                plan: list[dict] = []
                profile: dict = {}
                findings: list = []
                for stage in PIPELINE:
                    if stage != S.PREPARING:
                        transition(db, scan, stage)
                    if stage == S.PREPARING:
                        result = profile_workspace(ws)
                        plan, profile = result["analyzer_plan"], result["profile"]
                        scan.metadata_ = {**(scan.metadata_ or {}), **result}
                        db.commit()
                    elif stage == S.ANALYZING:
                        findings, engines = run_analysis(ws.src, ws.work, plan, settings)
                        save_findings(db, scan, findings)
                        scan.metadata_ = {**(scan.metadata_ or {}), "engines": engines,
                                          "finding_count": len(findings)}
                        db.commit()
                    elif stage == S.VERIFYING:
                        vstatus = run_verification(ws.src, ws.work, findings, profile, settings)
                        save_findings(db, scan, findings)  # persists evidence-level changes
                        scan.metadata_ = {**(scan.metadata_ or {}), "verification": vstatus}
                        db.commit()
                    elif stage == S.CORRELATING:
                        engines = (scan.metadata_ or {}).get("engines", {})
                        chains = correlate(findings)
                        paths = build_attack_paths(chains, findings)
                        gaps = find_security_gaps(profile, engines, [f.to_dict() for f in findings])
                        scan.metadata_ = {**(scan.metadata_ or {}),
                                          "evidence_chains": [c.to_dict() for c in chains],
                                          "attack_paths": [p.to_dict() for p in paths],
                                          "security_gaps": [g.to_dict() for g in gaps]}
                        db.commit()
                    elif stage == S.RISK_ASSESSMENT:
                        meta = scan.metadata_ or {}
                        path_objs = [SimpleNamespace(**p) for p in meta.get("attack_paths", [])]
                        gap_objs = [SimpleNamespace(**g) for g in meta.get("security_gaps", [])]
                        risk = risk_summary(findings, path_objs, gap_objs)
                        ml_priority = prioritize(findings)
                        investigations = []
                        if settings.investigator_enabled and findings:
                            by_fp = {f.fingerprint: f for f in findings}
                            top_fps = [r["fingerprint"] for r in ml_priority[:settings.max_investigations]]
                            for fp in top_fps:
                                f = by_fp.get(fp)
                                if f is None:
                                    continue
                                try:
                                    inv = investigate(f.to_dict())
                                    investigations.append(inv.to_dict())
                                except Exception as exc:  # one failed investigation must not sink the scan
                                    # Record only the error class, not potentially sensitive input/output.
                                    logger.warning("Investigation failed: %s", type(exc).__name__)
                        scan.metadata_ = {**meta, "risk": risk, "ml_priority": ml_priority,
                                          "investigations": investigations}
                        db.commit()
                    elif stage == S.POLICY_EVALUATION:
                        meta = scan.metadata_ or {}
                        policy_row = db.query(Policy).filter(Policy.org_id == scan.org_id).one_or_none()
                        rules = policy_row.rules if policy_row else None
                        version = policy_row.version if policy_row else 1
                        path_objs = [SimpleNamespace(**p) for p in meta.get("attack_paths", [])]
                        result = evaluate_policy(findings, path_objs, meta.get("security_gaps", []),
                                                 rules, version)
                        # A completed scan can still have incomplete analyzer coverage.
                        # Never advertise PASS when a planned scanner was skipped/failed.
                        incomplete = [name for name, result_ in meta.get("engines", {}).items()
                                      if result_.get("status") != "ok"]
                        verification = meta.get("verification") or {}
                        if any(f.category == "smart_contract" for f in findings):
                            if verification.get("status") != "ok" or verification.get("no_test", 0) or verification.get("unverified", 0):
                                incomplete.append("dynamic verification")
                        if incomplete:
                            if result.decision == "PASS":
                                result.decision = "WARN"
                            result.reasons.append("Incomplete analyzer coverage: " +
                                                  ", ".join(sorted(incomplete)))
                        scan.metadata_ = {**meta, "policy": result.to_dict()}
                        db.commit()
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            fail_or_dead_letter(db, scan, str(exc))
            raise
        return scan.status.value
    finally:
        db.close()
