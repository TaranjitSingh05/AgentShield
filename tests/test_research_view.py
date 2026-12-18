import json

from backend.app import create_app
from backend.research_view import comparison_payload

API_KEY = "unit-test-key"
SECRET = "UNIQUE_SECRET_DOCUMENT_BODY_DO_NOT_STORE"


def test_comparison_payload_drops_paths_and_document_text(tmp_path):
    outputs = tmp_path / "research" / "outputs"
    heldout = outputs / "heldout"
    heldout.mkdir(parents=True)
    (heldout / "heldout_metrics.csv").write_text(
        "detector,slice,category,n,accuracy,precision,recall,f1,false_positive_rate,"
        "total_seconds,mean_ms_per_example,support_malicious,support_benign,"
        "true_positives,false_positives,true_negatives,false_negatives,text\n"
        "rules_only,overall,all,2,1,1,1,0.5,0,0.2,12.5,1,1,1,0,1,0,"
        f"{SECRET}\n"
        "C:/secret/model,overall,all,2,1,1,1,0.5,0,0.2,12.5,1,1,1,0,1,0,hidden\n"
        "rules_only,category,instruction override,1,1,1,1,0.25,0,0.1,10,1,0,1,0,0,0,hidden\n",
        encoding="utf-8",
    )
    (outputs / "baseline_val_metrics.json").write_text(
        json.dumps(
            {
                "random_seed": 1,
                "train_rows": 3,
                "val_rows": 2,
                "models": {
                    "demo_model": {
                        "artifact": "C:/Users/secret/model.joblib",
                        "pretrained": {"huggingface_model_id": "org/hidden"},
                        "val_metrics": {
                            "precision": 0.5,
                            "recall": 0.25,
                            "f1": 0.3,
                            "false_positive_rate": 0.1,
                            "support_malicious": 4,
                            "support_benign": 5,
                        },
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    payload = comparison_payload(tmp_path)
    dumped = json.dumps(payload)
    assert SECRET not in dumped
    assert "joblib" not in dumped
    assert "huggingface" not in dumped
    assert "C:" not in dumped
    assert payload["heldout"]["overall"][0]["detector"] == "rules_only"
    assert payload["heldout"]["overall"][0]["f1"] == 0.5
    assert len(payload["heldout"]["overall"]) == 1
    assert payload["validation"]["models"]["demo_model"]["val_metrics"]["f1"] == 0.3
    assert "artifact" not in payload["validation"]["models"]["demo_model"]


def test_comparison_route_serves_sanitized_metrics(tmp_path):
    outputs = tmp_path / "research" / "outputs"
    outputs.mkdir(parents=True)
    (outputs / "baseline_val_metrics.json").write_text("{", encoding="utf-8")
    application = create_app(
        api_key=API_KEY,
        database_path=tmp_path / "scans.sqlite",
        testing=True,
        research_root=tmp_path,
    )
    response = application.test_client().get("/research/comparison", headers={"X-API-Key": API_KEY})
    assert response.status_code == 200
    body = response.get_json()
    assert body["validation"] is None
    assert body["heldout"] is None
    assert body["warnings"] == ["Validation metrics file could not be read."]
    assert "not guaranteed" in body["disclaimer"].lower()


def test_missing_research_files_are_empty(tmp_path):
    payload = comparison_payload(tmp_path)
    assert payload["heldout"] is None
    assert payload["validation"] is None
    assert payload["warnings"] == []
