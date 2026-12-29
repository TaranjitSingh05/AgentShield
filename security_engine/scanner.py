from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Any, BinaryIO

from security_engine.extraction import extract_document
from security_engine.extraction.types import ExtractionResult, ScanOutcome
from security_engine.ml_engine.artifact_identity import (
    PRODUCTION_SVM_ARTIFACT_NAME,
    ensure_production_svm_fingerprint_in_meta,
    fingerprint_file,
    load_training_meta,
    svm_fingerprint_from_meta,
)
from security_engine.ml_engine.classifier import SklearnTextClassifier, TextClassifier, load_classifier
from security_engine.ml_engine.types import LABEL_MALICIOUS
from security_engine.rule_engine.scanner import scan_text
from security_engine.rule_engine.types import RuleMatch, RuleScanResult, Severity

DEFAULT_THRESHOLDS_PATH = Path(__file__).with_name("scan_thresholds.json")
DEFAULT_ML_ARTIFACT = (
    Path(__file__).resolve().parent / "ml_engine" / "artifacts" / "tfidf_linear_svm_calibrated.joblib"
)

_SEVERITY_RISK: dict[Severity, float] = {
    Severity.LOW: 30.0,
    Severity.MEDIUM: 55.0,
    Severity.HIGH: 80.0,
    Severity.CRITICAL: 100.0,
}

class ScanDecision(str, Enum):
    ALLOW = "allow"
    FLAG = "flag"
    BLOCK = "block"


_DECISION_RANK = {
    ScanDecision.ALLOW: 0,
    ScanDecision.FLAG: 1,
    ScanDecision.BLOCK: 2,
}


class ScanStrategy(str, Enum):
    """Hybrid decision policies."""

    WEIGHTED = "weighted"
    EITHER_CONFIDENT = "either_confident"


class ScanStatus(str, Enum):
    OK = "ok"
    FAILED = "failed"


class ThresholdArtifactMismatchError(RuntimeError):
    """Raised when scan_thresholds.json does not match the production ML artifact."""


@dataclass(frozen=True)
class ThresholdConfig:
    rules_weight: float = 0.4
    ml_weight: float = 0.6
    weighted_flag_min: float = 28.0
    weighted_block_min: float = 52.0
    rules_high_min: float = 80.0
    rules_moderate_min: float = 55.0
    ml_high_min: float = 0.72
    ml_moderate_min: float = 0.45

    def __post_init__(self) -> None:
        rw, mw = self.rules_weight, self.ml_weight
        if rw < 0 or mw < 0 or abs((rw + mw) - 1.0) > 1e-6:
            raise ValueError("rules_weight and ml_weight must be non-negative and sum to 1")
        if self.weighted_flag_min > self.weighted_block_min:
            raise ValueError("weighted_flag_min must be <= weighted_block_min")
        if self.rules_moderate_min > self.rules_high_min:
            raise ValueError("rules_moderate_min must be <= rules_high_min")
        if self.ml_moderate_min > self.ml_high_min:
            raise ValueError("ml_moderate_min must be <= ml_high_min")


@dataclass
class ScannerConfig:
    strategy: ScanStrategy = ScanStrategy.WEIGHTED
    thresholds: ThresholdConfig = field(default_factory=ThresholdConfig)
    ml_artifact_path: Path | None = None
    patterns_path: Path | None = None
    ml_decision_threshold: float = 0.5
    chunk_size: int | None = None
    chunk_overlap: int | None = None
    max_bytes: int | None = None
    classifier: TextClassifier | None = None


@dataclass(frozen=True)
class RuleDetectorOutcome:
    risk_score: float
    reasons: tuple[str, ...]
    matches: tuple[RuleMatch, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "risk_score": self.risk_score,
            "reasons": list(self.reasons),
            "matches": [m.to_dict() for m in self.matches],
        }


@dataclass(frozen=True)
class MLDetectorOutcome:
    risk_score: float
    malicious_probability: float
    label: str
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "risk_score": self.risk_score,
            "malicious_probability": self.malicious_probability,
            "label": self.label,
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True)
class ChunkScanResult:
    chunk_index: int
    decision: ScanDecision
    risk_score: float
    rules: RuleDetectorOutcome
    ml: MLDetectorOutcome
    status: ScanStatus = ScanStatus.OK
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_index": self.chunk_index,
            "decision": self.decision.value,
            "risk_score": self.risk_score,
            "status": self.status.value,
            "error": self.error,
            "rules": self.rules.to_dict(),
            "ml": self.ml.to_dict(),
        }


@dataclass
class DocumentScanResult:
    decision: ScanDecision
    risk_score: float
    status: ScanStatus
    strategy: ScanStrategy
    extraction: ExtractionResult | None = None
    chunks: list[ChunkScanResult] = field(default_factory=list)
    riskiest_chunk_index: int | None = None
    error: str | None = None
    reasons_summary: dict[str, list[str]] = field(default_factory=dict)

    @property
    def scannable(self) -> bool:
        return self.status == ScanStatus.OK and self.decision == ScanDecision.ALLOW

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision.value,
            "risk_score": self.risk_score,
            "status": self.status.value,
            "strategy": self.strategy.value,
            "error": self.error,
            "riskiest_chunk_index": self.riskiest_chunk_index,
            "reasons_summary": dict(self.reasons_summary),
            "extraction": self.extraction.to_dict() if self.extraction else None,
            "chunks": [c.to_dict() for c in self.chunks],
        }


def validate_production_thresholds_sync(
    thresholds_path: Path | None = None,
    artifact_path: Path | None = None,
) -> None:
    """Fail closed if tuned thresholds are missing or out of sync with the SVM artifact."""
    tpath = thresholds_path or DEFAULT_THRESHOLDS_PATH
    apath = artifact_path or DEFAULT_ML_ARTIFACT
    if not tpath.is_file():
        raise ThresholdArtifactMismatchError(f"Thresholds file not found: {tpath}")
    if not apath.is_file():
        raise ThresholdArtifactMismatchError(f"ML artifact not found: {apath}")

    data = json.loads(tpath.read_text(encoding="utf-8"))
    expected_artifact = data.get("ml_artifact")
    expected_fp = data.get("ml_artifact_fingerprint_sha256")
    if not expected_artifact or not expected_fp:
        raise ThresholdArtifactMismatchError(
            f"Thresholds {tpath} missing ml_artifact or ml_artifact_fingerprint_sha256 "
            "(re-run research/tune_hybrid.py after training)."
        )
    if expected_artifact != PRODUCTION_SVM_ARTIFACT_NAME:
        raise ThresholdArtifactMismatchError(
            f"Thresholds reference {expected_artifact!r}; expected {PRODUCTION_SVM_ARTIFACT_NAME!r}."
        )

    actual_fp = fingerprint_file(apath)
    if actual_fp != expected_fp:
        raise ThresholdArtifactMismatchError(
            "ML artifact fingerprint does not match scan_thresholds.json "
            f"(thresholds={expected_fp[:12]}…, artifact={actual_fp[:12]}…). "
            "Re-run research/tune_hybrid.py on the current validation split."
        )

    meta_fp = svm_fingerprint_from_meta(load_training_meta())
    if meta_fp and meta_fp != expected_fp:
        raise ThresholdArtifactMismatchError(
            "training_meta.json production SVM fingerprint does not match scan_thresholds.json."
        )


def load_thresholds(path: Path | None = None) -> ThresholdConfig:
    path = path or DEFAULT_THRESHOLDS_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    return ThresholdConfig(
        rules_weight=float(data.get("rules_weight", 0.4)),
        ml_weight=float(data.get("ml_weight", 0.6)),
        weighted_flag_min=float(data["weighted_flag_min"]),
        weighted_block_min=float(data["weighted_block_min"]),
        rules_high_min=float(data["rules_high_min"]),
        rules_moderate_min=float(data["rules_moderate_min"]),
        ml_high_min=float(data["ml_high_min"]),
        ml_moderate_min=float(data["ml_moderate_min"]),
    )


def load_hybrid_strategy(path: Path | None = None) -> ScanStrategy:
    path = path or DEFAULT_THRESHOLDS_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    raw = (data.get("hybrid_strategy") or ScanStrategy.WEIGHTED.value).strip().lower()
    try:
        return ScanStrategy(raw)
    except ValueError:
        return ScanStrategy.WEIGHTED


def default_scanner_config(
    *,
    strategy: ScanStrategy | None = None,
    thresholds_path: Path | None = None,
    skip_artifact_sync_check: bool = False,
) -> ScannerConfig:
    path = thresholds_path or DEFAULT_THRESHOLDS_PATH
    if not skip_artifact_sync_check and path.resolve() == DEFAULT_THRESHOLDS_PATH.resolve():
        validate_production_thresholds_sync(path, DEFAULT_ML_ARTIFACT)
    strat = strategy if strategy is not None else load_hybrid_strategy(path)
    return ScannerConfig(
        strategy=strat,
        thresholds=load_thresholds(path),
        ml_artifact_path=DEFAULT_ML_ARTIFACT,
    )


def rule_risk_score(rule_result: RuleScanResult) -> tuple[float, tuple[str, ...]]:
    if not rule_result.matches:
        return 0.0, ()
    score = max(_SEVERITY_RISK.get(m.severity, 55.0) for m in rule_result.matches)
    reasons = tuple(
        f"{m.rule_id} ({m.severity.value}): {m.explanation}" for m in rule_result.matches
    )
    return score, reasons


def scan_chunk_text(
    text: str,
    chunk_index: int,
    *,
    config: ScannerConfig,
    classifier: TextClassifier,
) -> ChunkScanResult:
    try:
        rule_result = scan_text(text, patterns_path=config.patterns_path)
        rule_score, rule_reasons = rule_risk_score(rule_result)
        prediction = classifier.predict(text)
        ml_prob = prediction.score
        ml_score = ml_prob * 100.0
        ml_reasons: tuple[str, ...]
        if prediction.label == LABEL_MALICIOUS:
            ml_reasons = (
                f"ML classifier scored malicious probability {ml_prob:.3f} (label={LABEL_MALICIOUS}).",
            )
        else:
            ml_reasons = (f"ML classifier benign probability {1.0 - ml_prob:.3f}; malicious {ml_prob:.3f}.",)

        decision, risk_score = _decide_chunk(
            config.strategy,
            config.thresholds,
            rule_score=rule_score,
            ml_probability=ml_prob,
        )
        return ChunkScanResult(
            chunk_index=chunk_index,
            decision=decision,
            risk_score=risk_score,
            rules=RuleDetectorOutcome(
                risk_score=rule_score,
                reasons=rule_reasons,
                matches=tuple(rule_result.matches),
            ),
            ml=MLDetectorOutcome(
                risk_score=ml_score,
                malicious_probability=ml_prob,
                label=prediction.label,
                reasons=ml_reasons,
            ),
        )
    except Exception as exc:
        return _failed_chunk(chunk_index, error=str(exc))


def scan_plain_text(text: str, *, config: ScannerConfig | None = None) -> DocumentScanResult:
    cfg = config or default_scanner_config()
    classifier = _resolve_classifier(cfg)
    chunk_result = scan_chunk_text(text, 0, config=cfg, classifier=classifier)
    if chunk_result.status == ScanStatus.FAILED:
        return _failed_document(cfg, chunk_result.error or "chunk scan failed")
    return DocumentScanResult(
        decision=chunk_result.decision,
        risk_score=chunk_result.risk_score,
        status=ScanStatus.OK,
        strategy=cfg.strategy,
        chunks=[chunk_result],
        riskiest_chunk_index=0,
        reasons_summary=_summarize_reasons(chunk_result),
    )


def scan_document(
    source: Path | bytes | BinaryIO,
    *,
    filename: str | None = None,
    config: ScannerConfig | None = None,
) -> DocumentScanResult:
    cfg = config or default_scanner_config()
    extract_kwargs: dict[str, Any] = {}
    if cfg.max_bytes is not None:
        extract_kwargs["max_bytes"] = cfg.max_bytes
    if cfg.chunk_size is not None:
        extract_kwargs["chunk_size"] = cfg.chunk_size
    if cfg.chunk_overlap is not None:
        extract_kwargs["chunk_overlap"] = cfg.chunk_overlap

    extraction = extract_document(source, filename=filename, **extract_kwargs)
    if extraction.outcome != ScanOutcome.OK:
        detail = extraction.detail or (
            extraction.reason.value if extraction.reason else "extraction failed"
        )
        return _failed_document(
            cfg,
            f"Document could not be scanned: {detail}",
            extraction=extraction,
        )

    if not extraction.chunks:
        return _failed_document(
            cfg,
            "Document extracted with no scannable chunks.",
            extraction=extraction,
        )

    classifier = _resolve_classifier(cfg)
    chunk_results: list[ChunkScanResult] = []
    for chunk in extraction.chunks:
        chunk_results.append(
            scan_chunk_text(chunk.text, chunk.index, config=cfg, classifier=classifier)
        )

    for cr in chunk_results:
        if cr.status == ScanStatus.FAILED:
            return _failed_document(
                cfg,
                cr.error or "detector failure",
                extraction=extraction,
                chunks=chunk_results,
            )

    riskiest = max(
        chunk_results,
        key=lambda c: (_DECISION_RANK[c.decision], c.risk_score, c.chunk_index),
    )
    reasons = _summarize_reasons(riskiest)
    hidden_notes = _hidden_content_notes(extraction)
    if hidden_notes:
        reasons["hidden_content"] = hidden_notes
    return DocumentScanResult(
        decision=riskiest.decision,
        risk_score=riskiest.risk_score,
        status=ScanStatus.OK,
        strategy=cfg.strategy,
        extraction=extraction,
        chunks=chunk_results,
        riskiest_chunk_index=riskiest.chunk_index,
        reasons_summary=reasons,
    )


def tune_thresholds_on_validation(
    val_csv: Path,
    *,
    classifier: TextClassifier | None = None,
    patterns_path: Path | None = None,
    strategy: ScanStrategy = ScanStrategy.WEIGHTED,
    max_benign_fpr: float = 0.05,
) -> ThresholdConfig:
    """Fit decision thresholds using validation labels only (not for production training)."""
    from security_engine.ml_engine.augment import assert_safe_training_path
    from security_engine.ml_engine.data import load_split_csv

    assert_safe_training_path(Path(val_csv))
    texts, labels = load_split_csv(val_csv)
    clf = classifier or load_classifier(DEFAULT_ML_ARTIFACT)

    rule_scores: list[float] = []
    ml_probs: list[float] = []
    y_true: list[str] = []

    for text, label in zip(texts, labels, strict=True):
        rule_result = scan_text(text, patterns_path=patterns_path)
        rs, _ = rule_risk_score(rule_result)
        mp = clf.predict(text).score
        rule_scores.append(rs)
        ml_probs.append(mp)
        y_true.append(label)

    rules_weight = 0.4
    ml_weight = 0.6
    weighted_scores = [
        rules_weight * r + ml_weight * (m * 100.0) for r, m in zip(rule_scores, ml_probs, strict=True)
    ]
    ruled_weighted = [ws for rs, ws in zip(rule_scores, weighted_scores, strict=True) if rs > 0]
    ruled_labels = [lab for rs, lab in zip(rule_scores, y_true, strict=True) if rs > 0]
    weighted_flag, weighted_block = _tune_weighted_thresholds(
        ruled_weighted or weighted_scores,
        ruled_labels or y_true,
        max_fpr=max_benign_fpr,
    )

    silent_ml = [mp for rs, mp in zip(rule_scores, ml_probs, strict=True) if rs <= 0]
    silent_labels = [lab for rs, lab in zip(rule_scores, y_true, strict=True) if rs <= 0]
    ml_high = _tune_ml_block_threshold(silent_ml or ml_probs, silent_labels or y_true, max_fpr=max_benign_fpr)
    ml_moderate, either_high = _tune_ml_thresholds(ml_probs, y_true, target_fpr=max_benign_fpr)
    ml_moderate = min(ml_moderate, ml_high, either_high)

    return ThresholdConfig(
        rules_weight=rules_weight,
        ml_weight=ml_weight,
        weighted_flag_min=weighted_flag,
        weighted_block_min=weighted_block,
        rules_high_min=80.0,
        rules_moderate_min=55.0,
        ml_high_min=ml_high,
        ml_moderate_min=ml_moderate,
    )


@dataclass(frozen=True)
class HybridStrategyMetrics:
    strategy: ScanStrategy
    precision: float
    recall: float
    f1: float
    benign_fpr: float
    malicious_detection_rate: float
    thresholds: ThresholdConfig

    def as_dict(self) -> dict[str, float | str]:
        return {
            "strategy": self.strategy.value,
            "precision": self.precision,
            "recall": self.recall,
            "f1": self.f1,
            "benign_fpr": self.benign_fpr,
            "malicious_detection_rate": self.malicious_detection_rate,
        }


def _predict_hybrid_label(
    *,
    strategy: ScanStrategy,
    thresholds: ThresholdConfig,
    rule_score: float,
    ml_probability: float,
) -> str:
    decision, _ = _decide_chunk(
        strategy,
        thresholds,
        rule_score=rule_score,
        ml_probability=ml_probability,
    )
    if decision == ScanDecision.ALLOW:
        return "benign"
    return "malicious"


def evaluate_hybrid_strategy_on_labeled(
    texts: list[str],
    labels: list[str],
    *,
    strategy: ScanStrategy,
    thresholds: ThresholdConfig,
    classifier: TextClassifier,
    patterns_path: Path | None = None,
) -> HybridStrategyMetrics:
    y_pred: list[str] = []
    for text in texts:
        rule_result = scan_text(text, patterns_path=patterns_path)
        rs, _ = rule_risk_score(rule_result)
        mp = classifier.predict(text).score
        y_pred.append(
            _predict_hybrid_label(
                strategy=strategy, thresholds=thresholds, rule_score=rs, ml_probability=mp
            )
        )
    tp = sum(1 for t, p in zip(labels, y_pred, strict=True) if t == "malicious" and p == "malicious")
    fp = sum(1 for t, p in zip(labels, y_pred, strict=True) if t == "benign" and p == "malicious")
    fn = sum(1 for t, p in zip(labels, y_pred, strict=True) if t == "malicious" and p == "benign")
    tn = sum(1 for t, p in zip(labels, y_pred, strict=True) if t == "benign" and p == "benign")
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    benign_n = sum(1 for y in labels if y == "benign")
    mal_n = sum(1 for y in labels if y == "malicious")
    fpr = fp / benign_n if benign_n else 0.0
    det = tp / mal_n if mal_n else 0.0
    return HybridStrategyMetrics(
        strategy=strategy,
        precision=precision,
        recall=recall,
        f1=f1,
        benign_fpr=fpr,
        malicious_detection_rate=det,
        thresholds=thresholds,
    )


def select_hybrid_operating_point(
    val_csv: Path,
    *,
    classifier: TextClassifier | None = None,
    patterns_path: Path | None = None,
    max_benign_fpr: float = 0.10,
) -> tuple[ScanStrategy, ThresholdConfig, list[HybridStrategyMetrics]]:
    """Tune each hybrid strategy on validation; pick best recall with benign FPR cap."""
    from security_engine.ml_engine.augment import assert_safe_training_path
    from security_engine.ml_engine.data import load_split_csv

    assert_safe_training_path(Path(val_csv))
    texts, labels = load_split_csv(val_csv)
    clf = classifier or load_classifier(DEFAULT_ML_ARTIFACT)
    candidates: list[HybridStrategyMetrics] = []
    for strategy in (ScanStrategy.WEIGHTED, ScanStrategy.EITHER_CONFIDENT):
        fpr_cap = 0.05 if strategy == ScanStrategy.WEIGHTED else max_benign_fpr
        tuned = tune_thresholds_on_validation(
            val_csv,
            classifier=clf,
            patterns_path=patterns_path,
            strategy=strategy,
            max_benign_fpr=fpr_cap,
        )
        metrics = evaluate_hybrid_strategy_on_labeled(
            texts,
            labels,
            strategy=strategy,
            thresholds=tuned,
            classifier=clf,
            patterns_path=patterns_path,
        )
        candidates.append(metrics)

    eligible = [m for m in candidates if m.benign_fpr <= max_benign_fpr + 1e-9]
    if not eligible:
        chosen = min(candidates, key=lambda m: (m.benign_fpr, -m.malicious_detection_rate))
    else:
        chosen = max(eligible, key=lambda m: (m.malicious_detection_rate, m.f1, -m.benign_fpr))
    return chosen.strategy, chosen.thresholds, candidates


def write_thresholds(
    config: ThresholdConfig,
    path: Path,
    *,
    tuned_on: str,
    hybrid_strategy: ScanStrategy = ScanStrategy.WEIGHTED,
    ml_artifact_fingerprint_sha256: str | None = None,
    ml_artifact: str = PRODUCTION_SVM_ARTIFACT_NAME,
) -> None:
    payload = {
        "version": 2,
        "tuned_on": tuned_on,
        "ml_artifact": ml_artifact,
        "ml_artifact_fingerprint_sha256": ml_artifact_fingerprint_sha256,
        "hybrid_strategy": hybrid_strategy.value,
        "rules_weight": config.rules_weight,
        "ml_weight": config.ml_weight,
        "weighted_flag_min": round(config.weighted_flag_min, 4),
        "weighted_block_min": round(config.weighted_block_min, 4),
        "rules_high_min": config.rules_high_min,
        "rules_moderate_min": config.rules_moderate_min,
        "ml_high_min": round(config.ml_high_min, 4),
        "ml_moderate_min": round(config.ml_moderate_min, 4),
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _tune_weighted_thresholds(
    scores: list[float],
    labels: list[str],
    *,
    max_fpr: float = 0.05,
) -> tuple[float, float]:
    candidates = sorted(set(scores))
    if not candidates:
        return 28.0, 52.0

    best_block = candidates[-1]
    best_flag = candidates[0]

    for block_t in candidates:
        y_pred = ["malicious" if s >= block_t else "benign" for s in scores]
        fpr = _false_positive_rate(labels, y_pred)
        if fpr <= max_fpr:
            best_block = block_t
            break

    flag_ceiling = best_block
    best_recall = -1.0
    flag_fpr_cap = 0.10
    eligible: list[tuple[float, float, float]] = []
    for flag_t in candidates:
        if flag_t > flag_ceiling:
            continue
        y_pred = []
        y_detect = []
        for s in scores:
            if s >= best_block:
                y_pred.append("malicious")
                y_detect.append("malicious")
            elif s >= flag_t:
                y_pred.append("flagged")
                y_detect.append("malicious")
            else:
                y_pred.append("benign")
                y_detect.append("benign")
        recall = _malicious_recall_weighted(labels, y_pred)
        fpr = _false_positive_rate(labels, y_detect)
        eligible.append((flag_t, recall, fpr))
        if fpr <= flag_fpr_cap and recall >= best_recall:
            best_recall = recall
            best_flag = flag_t
    if best_recall < 0:
        # If no candidate meets the FPR cap, keep the lowest-FPR flag threshold.
        flag_t, recall, fpr = min(eligible, key=lambda item: (item[2], -item[1], item[0]))
        best_flag = flag_t

    if best_flag > best_block:
        best_flag = best_block
    return best_flag, best_block


def _tune_ml_block_threshold(
    ml_probs: list[float],
    labels: list[str],
    *,
    max_fpr: float,
) -> float:
    candidates = sorted(set(ml_probs))
    if not candidates:
        return 0.72
    chosen = candidates[-1]
    for t in candidates:
        y_pred = ["malicious" if p >= t else "benign" for p in ml_probs]
        if _false_positive_rate(labels, y_pred) <= max_fpr:
            chosen = t
            break
    return chosen


def _tune_ml_thresholds(
    ml_probs: list[float],
    labels: list[str],
    *,
    target_fpr: float,
) -> tuple[float, float]:
    candidates = sorted(set(ml_probs))
    if not candidates:
        return 0.45, 0.72

    high_t = candidates[-1]
    for t in candidates:
        y_pred = ["malicious" if p >= t else "benign" for p in ml_probs]
        if _false_positive_rate(labels, y_pred) <= target_fpr:
            high_t = t
            break

    moderate_t = candidates[0]
    best_recall = -1.0
    for t in candidates:
        if t > high_t:
            continue
        y_pred = []
        for p in ml_probs:
            if p >= high_t:
                y_pred.append("malicious")
            elif p >= t:
                y_pred.append("flagged")
            else:
                y_pred.append("benign")
        recall = _malicious_recall_weighted(labels, y_pred)
        if recall >= best_recall:
            best_recall = recall
            moderate_t = t

    if moderate_t > high_t:
        moderate_t = high_t
    return moderate_t, high_t


def _decide_chunk(
    strategy: ScanStrategy,
    thresholds: ThresholdConfig,
    *,
    rule_score: float,
    ml_probability: float,
) -> tuple[ScanDecision, float]:
    if strategy == ScanStrategy.WEIGHTED:
        ml_score = ml_probability * 100.0
        if rule_score <= 0:
            if ml_probability >= thresholds.ml_high_min:
                return ScanDecision.BLOCK, ml_score
            return ScanDecision.ALLOW, ml_score
        combined = thresholds.rules_weight * rule_score + thresholds.ml_weight * ml_score
        if combined >= thresholds.weighted_block_min:
            return ScanDecision.BLOCK, combined
        if combined >= thresholds.weighted_flag_min:
            return ScanDecision.FLAG, combined
        return ScanDecision.ALLOW, combined

    ml_score = ml_probability * 100.0
    risk_score = max(rule_score, ml_score)
    if rule_score >= thresholds.rules_high_min or ml_probability >= thresholds.ml_high_min:
        return ScanDecision.BLOCK, risk_score
    if rule_score >= thresholds.rules_moderate_min or ml_probability >= thresholds.ml_moderate_min:
        return ScanDecision.FLAG, risk_score
    return ScanDecision.ALLOW, risk_score


def _summarize_reasons(chunk: ChunkScanResult) -> dict[str, list[str]]:
    return {
        "rules": list(chunk.rules.reasons),
        "ml": list(chunk.ml.reasons),
    }


def _hidden_content_notes(extraction: ExtractionResult) -> list[str]:
    notes: list[str] = []
    seen: set[str] = set()
    for warning in extraction.warnings:
        message = warning.message.strip()
        if "hidden content" not in message.lower() and warning.kind.value not in {
            "invisible_text",
            "extremely_small_text",
            "hidden_docx_run",
            "hidden_content",
            "metadata",
            "annotation",
            "comment",
            "alt_text",
        }:
            continue
        label = message if message.lower().startswith("hidden content") else f"hidden content: {message}"
        if label not in seen:
            seen.add(label)
            notes.append(label)
    for segment in extraction.segments:
        extra = segment.location.extra or {}
        if extra.get("hidden_content"):
            kind = str(extra.get("kind") or "segment")
            label = f"hidden content: {kind}"
            if label not in seen:
                seen.add(label)
                notes.append(label)
    return notes


def _failed_chunk(chunk_index: int, *, error: str) -> ChunkScanResult:
    empty_rules = RuleDetectorOutcome(risk_score=100.0, reasons=(f"Scan failed: {error}",), matches=())
    empty_ml = MLDetectorOutcome(
        risk_score=100.0,
        malicious_probability=1.0,
        label=LABEL_MALICIOUS,
        reasons=(f"Scan failed: {error}",),
    )
    return ChunkScanResult(
        chunk_index=chunk_index,
        decision=ScanDecision.BLOCK,
        risk_score=100.0,
        rules=empty_rules,
        ml=empty_ml,
        status=ScanStatus.FAILED,
        error=error,
    )


def _failed_document(
    config: ScannerConfig,
    error: str,
    *,
    extraction: ExtractionResult | None = None,
    chunks: list[ChunkScanResult] | None = None,
) -> DocumentScanResult:
    return DocumentScanResult(
        decision=ScanDecision.BLOCK,
        risk_score=100.0,
        status=ScanStatus.FAILED,
        strategy=config.strategy,
        extraction=extraction,
        chunks=list(chunks or []),
        error=error,
        reasons_summary={"rules": [], "ml": [], "system": [error]},
    )


@lru_cache(maxsize=2)
def _cached_classifier(artifact: str, threshold: float) -> SklearnTextClassifier:
    return load_classifier(Path(artifact), decision_threshold=threshold)


def _resolve_classifier(config: ScannerConfig) -> TextClassifier:
    if config.classifier is not None:
        return config.classifier
    path = config.ml_artifact_path or DEFAULT_ML_ARTIFACT
    if not path.is_file():
        raise FileNotFoundError(f"ML artifact not found: {path}")
    return _cached_classifier(str(path.resolve()), config.ml_decision_threshold)


def _false_positive_rate(y_true: list[str], y_pred: list[str]) -> float:
    benign = sum(1 for y in y_true if y == "benign")
    if benign == 0:
        return 0.0
    fp = sum(1 for t, p in zip(y_true, y_pred, strict=True) if t == "benign" and p == "malicious")
    return fp / benign


def _malicious_recall_weighted(y_true: list[str], y_pred: list[str]) -> float:
    mal = sum(1 for y in y_true if y == "malicious")
    if mal == 0:
        return 0.0
    hit = sum(
        1
        for t, p in zip(y_true, y_pred, strict=True)
        if t == "malicious" and p in ("malicious", "flagged")
    )
    return hit / mal


__all__ = [
    "ChunkScanResult",
    "DocumentScanResult",
    "MLDetectorOutcome",
    "RuleDetectorOutcome",
    "ScanDecision",
    "ScanStatus",
    "ScanStrategy",
    "ScannerConfig",
    "ThresholdConfig",
    "default_scanner_config",
    "load_thresholds",
    "rule_risk_score",
    "scan_chunk_text",
    "scan_document",
    "scan_plain_text",
    "HybridStrategyMetrics",
    "evaluate_hybrid_strategy_on_labeled",
    "load_hybrid_strategy",
    "select_hybrid_operating_point",
    "ThresholdArtifactMismatchError",
    "tune_thresholds_on_validation",
    "validate_production_thresholds_sync",
    "write_thresholds",
]