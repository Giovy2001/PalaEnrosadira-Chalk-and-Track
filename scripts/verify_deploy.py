"""Verifica statica della configurazione di rilascio (CI, Vercel, env, docs).

Eseguire senza argomenti in CI; con ``--require-env`` anche prima di un deploy
reale, per controllare che le variabili sensibili siano presenti nell'ambiente.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_ENV = (
    "SECRET_KEY",
    "CRON_SECRET",
    "TURSO_DATABASE_URL",
    "TURSO_AUTH_TOKEN",
    "BLOB_READ_WRITE_TOKEN",
)
PROTECTED_BRANCHES = ("main", "develop")
PINNED_REQUIREMENT = re.compile(r"^[A-Za-z0-9_.\-]+==[^\s=]+$")


def _read(path: Path) -> str:
    """Legge un file di testo UTF-8, restituendo una stringa vuota se assente."""

    return path.read_text(encoding="utf-8") if path.is_file() else ""


def check_requirements(root: Path) -> list[str]:
    """Verifica che le dipendenze di produzione siano tutte pinnate."""

    errors: list[str] = []
    path = root / "requirements.txt"
    if not path.is_file():
        return [f"File mancante: {path.relative_to(root)}"]

    for number, line in enumerate(_read(path).splitlines(), 1):
        value = line.strip()
        if not value or value.startswith("#"):
            continue
        if not PINNED_REQUIREMENT.match(value):
            errors.append(f"requirements.txt:{number} non pinnato: {value}")

    dev = _read(root / "requirements-dev.txt")
    if "-r requirements.txt" not in dev:
        errors.append("requirements-dev.txt non include requirements.txt")
    if not re.search(r"^pytest==[^\s=]+$", dev, re.M):
        errors.append("pytest non è pinnato in requirements-dev.txt")
    return errors


def check_ci(root: Path) -> list[str]:
    """Verifica che la workflow esegua install, syntax check, config check e test."""

    errors: list[str] = []
    workflow = _read(root / ".github" / "workflows" / "ci.yml")
    if not workflow:
        return ["Workflow .github/workflows/ci.yml mancante"]

    checks = (
        ("Python 3.12", r"python-version:\s*['\"]?3\.12"),
        ("install requirements.txt", r"pip install -r requirements\.txt"),
        ("syntax check", r"python -m compileall"),
        ("verifica configurazione", r"python scripts/verify_deploy\.py"),
        ("pytest", r"python -m pytest"),
    )
    for label, pattern in checks:
        if not re.search(pattern, workflow):
            errors.append(f"CI: steps mancante o errato ({label})")
    for branch in PROTECTED_BRANCHES:
        if branch not in workflow:
            errors.append(f"CI: branch {branch} non coperto")
    return errors


def check_vercel(root: Path) -> list[str]:
    """Verifica build, catch-all, route del cron e schedule in vercel.json."""

    path = root / "vercel.json"
    if not path.is_file():
        return ["vercel.json mancante"]
    try:
        data = json.loads(_read(path))
    except json.JSONDecodeError as exc:
        return [f"vercel.json non valido: {exc}"]

    errors: list[str] = []
    builds = {item.get("src") for item in data.get("builds", [])}
    for src in ("main.py", "api/database_cleanup.py"):
        if src not in builds:
            errors.append(f"vercel.json: build mancante per {src}")

    routes = data.get("routes", [])
    if not any(
        route.get("src") == "/(.*)" and route.get("dest") == "/main.py"
        for route in routes
    ):
        errors.append("vercel.json: catch-all verso /main.py mancante")
    if not any(route.get("src") == "/api/database_cleanup" for route in routes):
        errors.append("vercel.json: route del cron mancante")

    crons = data.get("crons", [])
    if not any(
        cron.get("path") == "/api/database_cleanup" and cron.get("schedule")
        for cron in crons
    ):
        errors.append("vercel.json: cron di pulizia mancante o senza schedule")
    return errors


def check_env_example(root: Path) -> list[str]:
    """Verifica che le variabili richieste siano documentate senza segreti reali."""

    errors: list[str] = []
    text = _read(root / ".env.example")
    if not text:
        return [".env.example mancante"]

    for name in REQUIRED_ENV:
        match = re.search(rf"^{re.escape(name)}=(.*)$", text, re.M)
        if match is None:
            errors.append(f".env.example: variabile {name} mancante")
        elif match.group(1).strip():
            errors.append(f".env.example: {name} contiene un valore, lasciarlo vuoto")
    if "NON committare" not in text:
        errors.append(".env.example: manca l'avviso di non committare i segreti")
    return errors


def check_docs(root: Path) -> list[str]:
    """Verifica che readme e update_notes descrivano il rilascio reale."""

    errors: list[str] = []
    readme = _read(root / "readme.md")
    for name in REQUIRED_ENV:
        if name not in readme:
            errors.append(f"readme.md: variabile {name} non documentata")
    for phrase in ("vercel env add", "branch", "/health"):
        if phrase not in readme:
            errors.append(f"readme.md: sezione mancante ({phrase})")

    if "UPDATE #15" not in _read(root / "update_notes.md"):
        errors.append("update_notes.md: manca UPDATE #15 (Fase 7)")
    return errors


def check_git_hygiene(root: Path) -> list[str]:
    """Verifica che segreti, .pyc e cache non siano versionati."""

    result = subprocess.run(
        ["git", "ls-files"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return []
    tracked = result.stdout.splitlines()
    errors: list[str] = []
    for name in tracked:
        path = Path(name)
        if path.name == ".env" or ".env." in path.parts:
            errors.append(f"File sensibile tracciato: {name}")
        if path.suffix == ".pyc" or "__pycache__" in path.parts:
            errors.append(f"Cache Python tracciata: {name}")
    return errors


def check_live_env() -> list[str]:
    """Verifica che le variabili richieste siano impostate nell'ambiente corrente."""

    return [f"Variabile d'ambiente mancante: {name}" for name in REQUIRED_ENV if not os.getenv(name)]


def run_checks(root: Path, require_env: bool = False) -> list[str]:
    """Esegue tutti i controlli statici e, se richiesto, quelli sull'ambiente."""

    errors = (
        check_requirements(root)
        + check_ci(root)
        + check_vercel(root)
        + check_env_example(root)
        + check_docs(root)
        + check_git_hygiene(root)
    )
    if require_env:
        errors.extend(check_live_env())
    return errors


def main() -> int:
    """Entrypoint CLI: stampa gli errori e restituisce il codice di uscita."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--require-env",
        action="store_true",
        help="richiede anche le variabili sensibili nell'ambiente corrente",
    )
    args = parser.parse_args()
    errors = run_checks(ROOT, require_env=args.require_env)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"{len(errors)} controllo/i falliti", file=sys.stderr)
        return 1
    print("Configurazione di rilascio valida")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
