"""Condizioni d'uso (pagina statica)."""

from __future__ import annotations

from flask import render_template
from flask.typing import ResponseReturnValue


def render_use_condition() -> ResponseReturnValue:
    """Mostra il testo delle condizioni di utilizzo."""

    return render_template("use_condition.html")
