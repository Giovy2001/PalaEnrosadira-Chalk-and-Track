"""Condizioni d'uso (pagina statica)."""

from __future__ import annotations

from flask import render_template, request, url_for
from flask.typing import ResponseReturnValue


def render_use_condition() -> ResponseReturnValue:
    """Mostra il testo delle condizioni di utilizzo.

    Il parametro ``origin`` permette di tornare alla pagina da cui l'utente
    è arrivato: durante la creazione del profilo il ritorno non deve portare
    all'archivio, che l'utente non ha ancora esplorato.
    """

    origin = request.args.get("origin")
    if origin == "create_user":
        back_url = url_for("render_create_user")
        back_label = "Torna alla creazione profilo"
    else:
        back_url = url_for("render_home_archive")
        back_label = "Torna all'archivio"

    return render_template(
        "use_condition.html", back_url=back_url, back_label=back_label
    )
