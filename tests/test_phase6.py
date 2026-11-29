"""Test della Fase 6: layout condiviso, JS difeso, CSS valido e codice pulito."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
STATIC = ROOT / "static"


def _source_files() -> list[Path]:
    return [
        path
        for path in ROOT.rglob("*.py")
        if not any(part.startswith(".") or part == "tests" for part in path.parts)
    ]


def test_templates_extend_base_and_include_shared_nav():
    for path in TEMPLATES.rglob("*.html"):
        if path.name == "base.html" or path.parent.name == "partials":
            continue
        assert '{% extends "base.html" %}' in path.read_text(encoding="utf-8"), path

    base = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    assert '{% include "partials/bottom_nav.html" %}' in base
    assert base.count("<head>") == 1


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/archive",
        "/use_condition",
        "/profile",
        "/select_image",
        "/save_route",
        "/create_user",
    ],
)
def test_rendered_pages_share_one_head_nav_and_stylesheet(client, sample_user, path):
    html = client.get(path).get_data(as_text=True)
    assert html.count("<head>") == 1, path
    assert html.count('class="bottom-nav"') == 1, path
    assert html.count('href="/static/css/input.css"') == 1, path


def test_route_page_uses_same_layout(client, sample_route):
    html = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert html.count("<head>") == 1
    assert html.count('class="bottom-nav"') == 1
    assert html.count('href="/static/css/input.css"') == 1


def test_configuration_scripts_are_declared_in_head(client, sample_route):
    profile = client.get("/profile").get_data(as_text=True)
    assert profile.index("window.PROFILE_USER") < profile.index("</head>")

    route = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert route.index("window.holds") < route.index("</head>")

    save = client.get("/save_route").get_data(as_text=True)
    assert save.index("existingRoute") < save.index("</head>")


def test_js_guards_and_linked_assets(client, sample_route):
    js_dir = STATIC / "js"
    viewer = (js_dir / "holds_viewer.js").read_text(encoding="utf-8")
    betas = (js_dir / "betas.js").read_text(encoding="utf-8")
    profile_data = (js_dir / "profile" / "profile_data_request.js").read_text(encoding="utf-8")
    color = (js_dir / "profile" / "profile-color-switcher.js").read_text(encoding="utf-8")

    assert "typeof window.createHold" in viewer
    assert "typeof window.appFetch" in betas
    assert "typeof window.appFetch" in profile_data
    assert "typeof window.getUsername" in color
    assert not (js_dir / "username.js").exists()  # helper storico di localStorage

    pages = ("/", "/profile", f"/route_{sample_route}", "/create_route")
    html = "".join(client.get(path).get_data(as_text=True) for path in pages)
    sources = re.findall(r'src="(/static/js/[^"]+)"', html)
    assert sources
    for source in sources:
        assert (ROOT / source.lstrip("/")).is_file(), source


def test_css_has_no_legacy_declarations_and_mobile_rules():
    for path in (STATIC / "css").rglob("*.css"):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        assert "--tw-" not in text, path
        assert not re.search(r"grid-template-rows:\s*\d+\s*;", text), path
        assert not re.search(r"line-height:\s*\d+px", text), path

    archive = (STATIC / "css" / "home" / "archive.css").read_text(encoding="utf-8")
    explore = (STATIC / "css" / "home" / "explore.css").read_text(encoding="utf-8")
    assert "@media (max-width: 480px)" in archive
    assert "@media (max-width: 480px)" in explore

    create = (STATIC / "css" / "create.css").read_text(encoding="utf-8")
    assert re.search(r"#holdContainer\s*\{[^}]*touch-action:\s*none", create)
    back = (STATIC / "css" / "return_button.css").read_text(encoding="utf-8")
    assert ".back .default-button" in back


def test_python_functions_are_documented_and_annotated():
    for path in _source_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                assert node.returns is not None, f"{path}:{node.lineno} {node.name}"
                assert ast.get_docstring(node), f"{path}:{node.lineno} {node.name}"


def test_python_sources_have_no_unused_imports():
    for path in _source_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported: dict[str, int] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported[alias.asname or alias.name.split(".")[0]] = node.lineno
            elif isinstance(node, ast.ImportFrom) and node.module != "__future__":
                for alias in node.names:
                    imported[alias.asname or alias.name] = node.lineno

        used = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        used |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
        for name, line in imported.items():
            assert name in used, f"{path}:{line} import {name} non utilizzato"
