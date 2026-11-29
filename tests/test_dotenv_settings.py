"""Verifica che il file .env venga letto e che la shell abbia priorità."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]

PROBE = """\
import sys
sys.path.insert(0, {root!r})
import settings
print(settings.ADMIN_USERS)
"""


def _run_probe(tmp_path: Path, env: dict[str, str]) -> str:
    script = tmp_path / "probe.py"
    script.write_text(PROBE.format(root=str(ROOT)), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def _admin_users_from_dotenv() -> tuple[str, ...]:
    values = dotenv_values(ROOT / ".env")
    return tuple(
        name.strip() for name in values.get("ADMIN_USERS", "").split(",") if name.strip()
    )


def test_settings_load_admin_users_from_dotenv(tmp_path):
    env = os.environ.copy()
    env.pop("ADMIN_USERS", None)

    assert _run_probe(tmp_path, env) == str(_admin_users_from_dotenv())


def test_shell_environment_overrides_dotenv(tmp_path):
    env = os.environ.copy()
    env["ADMIN_USERS"] = "ShellAdmin"

    assert _run_probe(tmp_path, env) == "('ShellAdmin',)"
