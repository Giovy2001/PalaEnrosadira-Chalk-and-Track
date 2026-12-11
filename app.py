"""Application factory di Chalk & Track."""

from __future__ import annotations

import settings
from flask import Flask, jsonify, render_template, request, session
from flask.typing import ResponseReturnValue
from werkzeug.exceptions import RequestEntityTooLarge

import global_values
from utils import auth


def _error_response(status: int, message: str) -> ResponseReturnValue:
    """Restituisce un errore JSON per le API e HTML per le pagine."""

    if request.path.startswith("/backend_") or request.path.startswith("/api/"):
        return jsonify({"success": False, "message": message}), status
    return render_template("error.html", status=status, message=message), status


def create_app() -> Flask:
    """Crea e configura l'istanza Flask, registrando tutte le route."""

    global_values.load_database()

    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config["SECRET_KEY"] = settings.SECRET_KEY
    app.config["DEBUG"] = settings.DEBUG
    app.config["MAX_CONTENT_LENGTH"] = settings.MAX_CONTENT_LENGTH
    app.config["RUN_LOCALLY"] = global_values.RUN_LOCALLY

    from pages import admin, claim, create, edit, index, use_condition, view
    from pages.backend import backend_auth, backend_profile
    from pages.home import home_explore, home_profile

    @app.before_request
    def restore_session_from_token() -> None:
        """Ripristina l'identità da token o sessione prima di ogni richiesta."""

        auth.restore_from_request()

    @app.context_processor
    def inject_auth_context() -> dict[str, object]:
        """Espone identità e token ai template attraverso il contesto Jinja."""

        username = auth.current_username()
        return {
            "current_user": username,
            "auth_token": session.get("auth_token"),
            "is_admin": bool(username and username in settings.ADMIN_USERS),
        }

    for status, message in (
        (400, "Richiesta non valida"),
        (401, "Accedi per continuare"),
        (403, "Non hai il permesso di eseguire questa operazione"),
        (404, "Pagina o blocco non trovato"),
        (405, "Metodo non consentito"),
        (413, "File troppo grande"),
        (500, "Errore interno del server"),
    ):
        app.register_error_handler(
            status, lambda error, code=status, text=message: _error_response(code, text)
        )

    @app.errorhandler(RequestEntityTooLarge)
    def upload_too_large(error: RequestEntityTooLarge) -> ResponseReturnValue:
        """Mostra un messaggio leggibile quando l'upload supera il limite."""

        message = (
            f"File troppo grande (massimo {settings.MAX_CONTENT_LENGTH // (1024 * 1024)} MB)"
        )
        if request.path.startswith("/backend_") or request.path.startswith("/api/"):
            return jsonify({"success": False, "message": message}), 413
        return render_template("select_image.html", error=message), 413

    # Pagine
    app.add_url_rule("/", view_func=home_explore.render_home_explore)
    app.add_url_rule(
        "/profile",
        view_func=home_profile.render_home_profile,
        methods=["GET"],
    )
    app.add_url_rule(
        "/create_user",
        view_func=home_profile.render_create_user,
        methods=["GET", "POST"],
    )
    app.add_url_rule("/archive", view_func=index.render_home_archive)
    app.add_url_rule("/use_condition", view_func=use_condition.render_use_condition)

    app.add_url_rule(
        "/route_<int:route_id>", view_func=view.view_route, methods=["GET", "POST"]
    )
    app.add_url_rule(
        "/edit_route_<int:route_id>",
        view_func=edit.edit_name_description,
        methods=["GET", "POST"],
    )
    app.add_url_rule(
        "/edit_holds_<int:route_id>",
        view_func=edit.edit_holds,
        methods=["GET", "POST"],
    )
    app.add_url_rule(
        "/select_edit_part_<int:route_id>",
        view_func=edit.select_edit_part,
        methods=["GET"],
    )
    app.add_url_rule(
        "/edit_order_<int:route_id>",
        view_func=edit.edit_order,
        methods=["GET", "POST"],
    )

    app.add_url_rule(
        "/select_image", view_func=create.select_image, methods=["GET", "POST"]
    )
    app.add_url_rule(
        "/resume_image_<int:draft_id>", view_func=create.resume_image, methods=["GET"]
    )
    app.add_url_rule(
        "/discard_image_<int:draft_id>",
        view_func=create.discard_image,
        methods=["POST"],
    )
    app.add_url_rule(
        "/create_route", view_func=create.create_route, methods=["GET", "POST"]
    )
    app.add_url_rule(
        "/save_route", view_func=create.save_route, methods=["GET", "POST"]
    )
    app.add_url_rule("/claim", view_func=claim.claim_page, methods=["GET"])
    app.add_url_rule("/claim/redeem", view_func=claim.redeem_code, methods=["POST"])
    app.add_url_rule(
        "/claim/request", view_func=claim.request_ownership, methods=["POST"]
    )
    app.add_url_rule("/transfer_code", view_func=claim.transfer_code, methods=["POST"])

    # Area admin
    app.add_url_rule(
        "/admin/claims",
        endpoint="admin_claims",
        view_func=admin.claims,
        methods=["GET"],
    )
    app.add_url_rule(
        "/admin/claim/<int:request_id>",
        endpoint="admin_claim_detail",
        view_func=admin.claim_detail,
        methods=["GET", "POST"],
    )
    app.add_url_rule(
        "/admin/users",
        endpoint="admin_users",
        view_func=admin.user_management,
        methods=["GET", "POST"],
    )

    # API JSON
    app.add_url_rule(
        "/backend_login", view_func=backend_auth.login, methods=["POST"]
    )
    app.add_url_rule(
        "/backend_logout", view_func=backend_auth.logout, methods=["POST"]
    )
    app.add_url_rule(
        "/backend_update_color",
        view_func=backend_profile.update_color,
        methods=["POST"],
    )
    app.add_url_rule(
        "/backend_get_profile",
        view_func=backend_profile.get_profile,
        methods=["POST"],
    )
    app.add_url_rule(
        "/backend_get_completed",
        view_func=backend_profile.get_completed,
        methods=["POST"],
    )
    app.add_url_rule(
        "/backend_complete_route",
        view_func=backend_profile.complete_route,
        methods=["POST"],
    )
    app.add_url_rule(
        "/backend_search_routes",
        view_func=backend_profile.search_routes,
        methods=["POST"],
    )
    app.add_url_rule(
        "/backend_add_beta",
        view_func=backend_profile.add_beta,
        methods=["POST"],
    )
    app.add_url_rule(
        "/backend_edit_beta",
        view_func=backend_profile.edit_beta,
        methods=["POST"],
    )
    app.add_url_rule(
        "/backend_del_beta",
        view_func=backend_profile.del_beta,
        methods=["POST"],
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        """Endpoint di controllo per il deploy."""

        return {"status": "ok"}

    return app
