"""Verifiche statiche della lente di ingrandimento delle prese."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "static"
TEMPLATES = ROOT / "templates"


def test_hold_magnifier_markup_and_script_are_wired():
    html = (TEMPLATES / "create_route.html").read_text(encoding="utf-8")
    assert 'id="holdMagnifier"' in html
    assert 'aria-hidden="true"' in html
    for part in ("hold-magnifier__photo", "hold-magnifier__ring", "hold-magnifier__constraint"):
        assert part in html
    assert "filename='js/hold_magnifier.js'" in html
    assert "filename='js/holds_selector.js'" in html


def test_hold_magnifier_css_uses_a_fixed_size_and_ignores_touches():
    css = (STATIC / "css" / "holds.css").read_text(encoding="utf-8")
    assert ".hold-magnifier {" in css
    assert "width: 120px" in css
    assert "height: 120px" in css
    assert "pointer-events: none" in css
    assert ".hold-magnifier.is-visible" in css
    assert "border-radius: var(--radius-full)" in css
    assert re.search(r"\.hold-magnifier__photo\s*\{[^}]*overflow:\s*hidden", css)
    create = (STATIC / "css" / "create.css").read_text(encoding="utf-8")
    assert re.search(r"\.photo-frame\s*\{[^}]*position:\s*relative", create)


def test_hold_magnifier_js_exposes_api_and_keeps_lens_constant():
    js = (STATIC / "js" / "hold_magnifier.js").read_text(encoding="utf-8")
    assert "LENS_SIZE = 120" in js
    assert "MAX_ZOOM = 3" in js
    assert "backgroundPosition" in js
    assert "window.holdMagnifier = { show, update, hide }" in js

    selector = (STATIC / "js" / "holds_selector.js").read_text(encoding="utf-8")
    assert "holdMagnifier.show" in selector
    assert "holdMagnifier.update" in selector
    assert "holdMagnifier.hide" in selector
    assert "startDrag(event, created)" in selector
