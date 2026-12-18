"""Environment loading and missing-key errors. Values are never asserted by printing them."""

from __future__ import annotations

import importlib.util
import logging
import os
from pathlib import Path

import pytest

from agent.model import HttpLanguageModel, MockLanguageModel, model_from_env
from backend.app import create_app
from backend.config import API_KEY_ENV, load_api_key
from project_env import (
    DEMO_ENV_VARS,
    REQUIRED_DEMO_VARS,
    load_project_env,
    presence,
    require_demo_environment,
)

CANARY = "canary-key-value-not-for-logs"


def _check_env_module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "check_env.py"
    spec = importlib.util.spec_from_file_location("check_env_script", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_presence_reports_set_or_missing_without_the_value():
    assert presence(None) == "missing"
    assert presence("") == "missing"
    assert presence("   ") == "missing"
    assert presence(CANARY) == "set"
    assert CANARY not in presence(CANARY)


def test_missing_scan_key_names_the_variable_only(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv(API_KEY_ENV, raising=False)
    monkeypatch.setenv("AGENTSHIELD_MODEL_API_KEY", CANARY)
    with pytest.raises(RuntimeError) as exc:
        load_api_key(required=True)
    message = str(exc.value)
    assert API_KEY_ENV in message
    assert CANARY not in message


def test_whitespace_scan_key_is_missing(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(API_KEY_ENV, "  \t  ")
    with pytest.raises(RuntimeError) as exc:
        load_api_key(required=True)
    assert API_KEY_ENV in str(exc.value)
    assert "\t" not in str(exc.value)


def test_api_startup_stops_before_serving_when_key_is_missing(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr("project_env.load_project_env", lambda *args, **kwargs: None)
    monkeypatch.delenv(API_KEY_ENV, raising=False)

    def fail_if_called():
        raise AssertionError("Flask app was created without a scan key")

    monkeypatch.setattr("backend.app.create_app", fail_if_called)
    from backend.app import main

    with pytest.raises(SystemExit) as exc:
        main()
    message = str(exc.value)
    assert API_KEY_ENV in message
    assert CANARY not in message


def test_create_app_outside_tests_requires_the_env_key(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.delenv(API_KEY_ENV, raising=False)
    with pytest.raises(RuntimeError) as exc:
        create_app(database_path=tmp_path / "scans.sqlite", testing=False)
    assert API_KEY_ENV in str(exc.value)


def test_demo_startup_names_every_missing_variable(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setattr("project_env.load_project_env", lambda *args, **kwargs: None)
    for name in REQUIRED_DEMO_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("UNRELATED_SECRET", CANARY)

    from agent.__main__ import main

    assert main([]) == 1
    captured = capsys.readouterr()
    for name in REQUIRED_DEMO_VARS:
        assert name in captured.err
    assert CANARY not in captured.err
    assert CANARY not in captured.out


def test_demo_usage_does_not_print_keys(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setattr("project_env.load_project_env", lambda *args, **kwargs: None)
    monkeypatch.setenv("AGENTSHIELD_MODEL_PROVIDER", "openai")
    monkeypatch.setenv("AGENTSHIELD_MODEL_API_KEY", CANARY)
    monkeypatch.setenv("AGENTSHIELD_API_KEY", CANARY + "-scan")

    from agent.__main__ import main

    assert main([]) == 2
    captured = capsys.readouterr()
    assert CANARY not in captured.out
    assert CANARY not in captured.err


def test_invalid_provider_error_does_not_echo_the_value(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AGENTSHIELD_MODEL_PROVIDER", CANARY)
    monkeypatch.setenv("AGENTSHIELD_MODEL_API_KEY", "present")
    monkeypatch.setenv("AGENTSHIELD_API_KEY", "present")
    with pytest.raises(RuntimeError) as exc:
        require_demo_environment()
    message = str(exc.value)
    assert "AGENTSHIELD_MODEL_PROVIDER" in message
    assert CANARY not in message


def test_mock_model_is_the_default_and_makes_no_network_call(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("AGENTSHIELD_MODEL_PROVIDER", raising=False)
    monkeypatch.delenv("AGENTSHIELD_MODEL_API_KEY", raising=False)

    def fail_open(*args, **kwargs):
        raise AssertionError("a test tried to call a model provider")

    monkeypatch.setattr("urllib.request.urlopen", fail_open)
    model = model_from_env()
    assert isinstance(model, MockLanguageModel)
    reply = model.complete([{"role": "user", "content": CANARY}], [])
    assert CANARY not in reply.text


def test_real_provider_without_a_key_names_the_variable(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AGENTSHIELD_MODEL_PROVIDER", "openai")
    monkeypatch.delenv("AGENTSHIELD_MODEL_API_KEY", raising=False)
    monkeypatch.setenv("AGENTSHIELD_API_KEY", CANARY)
    with pytest.raises(RuntimeError) as exc:
        HttpLanguageModel.from_env()
    message = str(exc.value)
    assert "AGENTSHIELD_MODEL_API_KEY" in message
    assert CANARY not in message


def test_model_repr_hides_the_api_key():
    model = HttpLanguageModel(provider="openai", api_key=CANARY, model_name="gpt-4o-mini")
    assert CANARY not in repr(model)


def test_api_responses_do_not_include_the_key(tmp_path: Path):
    from security_engine.scanner import DocumentScanResult, ScanDecision, ScanStatus, ScanStrategy

    def allow_text(text: str, config=None) -> DocumentScanResult:
        return DocumentScanResult(
            decision=ScanDecision.ALLOW,
            risk_score=0.0,
            status=ScanStatus.OK,
            strategy=ScanStrategy.WEIGHTED,
        )

    application = create_app(
        api_key=CANARY,
        database_path=tmp_path / "scans.sqlite",
        scan_plain_text_fn=allow_text,
        testing=True,
    )
    client = application.test_client()
    denied = client.post("/scan/text", json={"text": "hello"})
    body = denied.get_data(as_text=True)
    assert denied.status_code == 401
    assert CANARY not in body

    accepted = client.post(
        "/scan/text",
        json={"text": "hello from the scanner"},
        headers={"X-API-Key": CANARY},
    )
    assert CANARY not in accepted.get_data(as_text=True)


def test_check_env_prints_status_only(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    module = _check_env_module()
    monkeypatch.setattr(module.project_env, "load_project_env", lambda *args, **kwargs: None)
    monkeypatch.setenv("AGENTSHIELD_API_KEY", CANARY)
    monkeypatch.setenv("AGENTSHIELD_MODEL_PROVIDER", "openai")
    monkeypatch.delenv("AGENTSHIELD_MODEL_API_KEY", raising=False)
    monkeypatch.setenv("AGENTSHIELD_MODEL_NAME", "   ")

    assert module.main() == 1
    output = capsys.readouterr().out
    assert CANARY not in output
    assert "AGENTSHIELD_API_KEY: set" in output
    assert "AGENTSHIELD_MODEL_PROVIDER: set" in output
    assert "AGENTSHIELD_MODEL_API_KEY: missing" in output
    assert "AGENTSHIELD_MODEL_NAME: missing" in output
    for line in output.splitlines():
        assert line.endswith(": set") or line.endswith(": missing")


def test_dotenv_load_does_not_put_values_in_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    for name in DEMO_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "AGENTSHIELD_MODEL_PROVIDER=openai\n"
        f"AGENTSHIELD_MODEL_API_KEY={CANARY}\n"
        "AGENTSHIELD_MODEL_NAME=gpt-4o-mini\n"
        "AGENTSHIELD_API_KEY=\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("project_env._loaded", False)
    caplog.set_level(logging.DEBUG)
    load_project_env(env_file, force=True)
    assert presence(os.environ.get("AGENTSHIELD_MODEL_API_KEY")) == "set"
    with pytest.raises(RuntimeError) as exc:
        require_demo_environment()
    message = str(exc.value)
    assert "AGENTSHIELD_API_KEY" in message
    assert "AGENTSHIELD_MODEL_API_KEY" not in message
    assert CANARY not in message
    assert CANARY not in caplog.text


def test_gitignore_ignores_env_files_but_not_the_example():
    root = Path(__file__).resolve().parents[1]
    text = (root / ".gitignore").read_text(encoding="utf-8")
    assert ".env\n" in text or text.splitlines().count(".env") >= 1
    assert ".env.*" in text
    assert "!.env.example" in text
    cursorignore = (root / ".cursorignore").read_text(encoding="utf-8")
    assert ".env" in cursorignore.splitlines()
