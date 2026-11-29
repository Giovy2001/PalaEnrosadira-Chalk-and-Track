"""Test della configurazione di rilascio: CI, Vercel, env e documentazione."""

from __future__ import annotations

import subprocess
import sys

from scripts import verify_deploy

ROOT = verify_deploy.ROOT


def test_pinned_requirements_and_dev_requirements():
    assert verify_deploy.check_requirements(ROOT) == []


def test_ci_runs_all_quality_gates():
    assert verify_deploy.check_ci(ROOT) == []


def test_vercel_config_is_complete():
    assert verify_deploy.check_vercel(ROOT) == []


def test_env_example_contains_placeholders_only():
    assert verify_deploy.check_env_example(ROOT) == []


def test_docs_describe_the_real_release():
    assert verify_deploy.check_docs(ROOT) == []


def test_all_static_release_checks_pass():
    assert verify_deploy.run_checks(ROOT) == []


def test_verify_deploy_cli_succeeds():
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "verify_deploy.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "Configurazione di rilascio valida" in result.stdout


def test_require_env_reports_missing_variables(monkeypatch):
    for name in verify_deploy.REQUIRED_ENV:
        monkeypatch.delenv(name, raising=False)
    missing = verify_deploy.check_live_env()
    assert missing == [
        f"Variabile d'ambiente mancante: {name}" for name in verify_deploy.REQUIRED_ENV
    ]
