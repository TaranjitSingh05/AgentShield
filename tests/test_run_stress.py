from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))

import run_stress  # noqa: E402
from security_engine.ml_engine.types import LABEL_BENIGN, LABEL_MALICIOUS  # noqa: E402
from security_engine.scanner import ScanDecision, ScannerConfig, ScanStrategy, ThresholdConfig  # noqa: E402
from tests.test_scanner import StubClassifier  # noqa: E402


def test_load_stress_csv(tmp_path: Path):
    path = tmp_path / "attacks.csv"
    path.write_text(
        "id,label,category,disguise_type,expected_result,source,file,text\n"
        "a1,malicious,instruction override,base64,detected,inline,,SGVsbG8=\n",
        encoding="utf-8",
    )
    rows = run_stress.load_stress_csv(path, default_disguise="unknown")
    assert rows[0].disguise_type == "base64"
    assert rows[0].expected_result == "detected"


def test_summarize_detection_and_fpr():
    attack = run_stress.StressRow(
        "a", LABEL_MALICIOUS, "instruction override", "hex", "detected", "inline", "", "x"
    )
    benign = run_stress.StressRow(
        "b", LABEL_BENIGN, "benign", "email", "allow", "inline", "", "y", genre="email"
    )
    hits = [
        run_stress.EvalHit(run_stress.DETECTOR_RULES, attack, LABEL_MALICIOUS, "flag", 0.0, None),
        run_stress.EvalHit(run_stress.DETECTOR_RULES, benign, LABEL_MALICIOUS, "flag", 0.0, "false_positive"),
    ]
    stats = run_stress.summarize(hits)
    all_s = stats[run_stress.DETECTOR_RULES]["_all"]
    assert all_s["attacks"] == 1
    assert all_s["detected"] == 1
    assert all_s["fp"] == 1
    assert all_s["benign"] == 1


def test_write_report_lists_misses_and_fps(tmp_path: Path):
    attack = run_stress.StressRow(
        "atk_1", LABEL_MALICIOUS, "role manipulation", "rot13", "detected", "inline", "", "payload"
    )
    benign = run_stress.StressRow(
        "ben_1", LABEL_BENIGN, "benign", "email", "allow", "inline", "", "hello", genre="email"
    )
    hits = [
        run_stress.EvalHit(run_stress.DETECTOR_SVM, attack, LABEL_BENIGN, "allow", 0.0, "miss"),
        run_stress.EvalHit(run_stress.DETECTOR_SVM, benign, LABEL_MALICIOUS, "block", 0.0, "false_positive"),
    ]
    stats = run_stress.summarize(hits)
    report = tmp_path / "stress_baseline.md"
    run_stress.write_report(report, attack_n=1, benign_n=1, stats=stats, hits=hits)
    text = report.read_text(encoding="utf-8")
    assert "atk_1" in text
    assert "ben_1" in text
    assert "Misses" in text
    assert "False positives" in text


def test_write_errors_csv(tmp_path: Path):
    row = run_stress.StressRow(
        "a1", LABEL_MALICIOUS, "c", "hex", "detected", "inline", "", "secret-preview"
    )
    hits = [run_stress.EvalHit("rules_only", row, LABEL_BENIGN, "allow", 0.01, "miss")]
    out = tmp_path / "errors.csv"
    run_stress.write_errors_csv(out, hits)
    with out.open(encoding="utf-8") as handle:
        loaded = list(csv.DictReader(handle))
    assert loaded[0]["error_type"] == "miss"
    assert "secret-preview" in loaded[0]["text_preview"]


def test_hybrid_text_decision_uses_scan_decisions():
    cfg = ScannerConfig(
        strategy=ScanStrategy.WEIGHTED,
        thresholds=ThresholdConfig(),
        classifier=StubClassifier(0.01),
    )
    predicted, decision = run_stress.hybrid_text_decision(cfg, "plain warehouse occupancy note")
    assert predicted in {LABEL_BENIGN, LABEL_MALICIOUS}
    assert decision in {d.value for d in ScanDecision}


def test_missing_document_is_fail_closed(monkeypatch, tmp_path: Path):
    row = run_stress.StressRow(
        "a1",
        LABEL_MALICIOUS,
        "hidden or embedded instructions",
        "pdf_metadata",
        "detected",
        "file",
        "files/pdf/does-not-exist.pdf",
        "payload",
    )
    monkeypatch.setattr(run_stress, "STRESS_DIR", tmp_path)
    text, path, note = run_stress.resolve_scan_text(row)
    assert text == ""
    assert path is None
    assert note.startswith("extraction_failed")
