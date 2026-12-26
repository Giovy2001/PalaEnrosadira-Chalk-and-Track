"""Test della Fase 5: Esplora, Archivio, Bete e bottom nav."""

from __future__ import annotations

import re
from pathlib import Path

import global_values
from route_constants import MIN_POINTS_TO_ADD_BETA
from scripts.database_sql import sql_betas, sql_routes, sql_users
from utils import auth


def _login(client, username: str) -> str:
    token = auth.issue_token(username)
    assert client.post("/backend_login", json={"auth_token": token}).status_code == 200
    return token


def _add_route(conn, author: str, name: str, grade: str = "6A") -> int:
    return sql_routes.add_route(
        conn,
        {
            "route_name": name,
            "author": author,
            "route_grade": grade,
            "route_description": "Descrizione",
            "image_url": "/static/test.jpg",
        },
        [
            {
                "x": 0.5,
                "y": 0.5,
                "size": 2,
                "progression_id": "start",
                "constraint_id": "normal",
            }
        ],
    )


# --- Esplora ----------------------------------------------------------------


def test_explore_shows_description_and_toggle_markup(client, sample_user, sample_route):
    html = client.get("/").get_data(as_text=True)
    assert "Descrizione" in html
    assert 'class="explore-slide__description"' in html
    assert 'class="explore-slide__toggle"' in html
    assert 'aria-expanded="false"' in html

    explore_js = (
        Path(__file__).resolve().parents[1] / "static/js/explore.js"
    ).read_text(encoding="utf-8")
    assert "route_description" in explore_js
    assert "explore-slide__description" in explore_js
    assert "mostra meno" in explore_js


def test_explore_omits_description_block_when_missing(client, sample_user):
    conn = global_values.get_connection()
    sql_routes.add_route(
        conn,
        {
            "route_name": "Senza descrizione",
            "author": sample_user,
            "route_grade": "6A",
            "route_description": "",
            "image_url": "/static/test.jpg",
        },
        [],
    )
    html = client.get("/").get_data(as_text=True)
    assert "Senza descrizione" in html
    assert html.count('class="explore-slide__description"') == 0
    assert 'class="explore-slide__caption"' not in html


def test_explore_keeps_completed_routes_with_check(client, sample_user, sample_route):
    conn = global_values.get_connection()
    sql_users.edit_completed_routes(conn, sample_user, [sample_route])
    _login(client, sample_user)

    html = client.get("/").get_data(as_text=True)
    assert "Via di prova" in html
    assert "Completato" in html
    assert "fa-check" in html


def test_explore_does_not_mark_uncompleted_routes(client, sample_route):
    html = client.get("/").get_data(as_text=True)
    assert "Via di prova" in html
    assert "Completato" not in html


def test_explore_empty_state(client):
    html = client.get("/").get_data(as_text=True)
    assert "Non ci sono blocchi da mostrare" in html
    assert "Crea un blocco" in html
    assert 'class="explore-grid' not in html


def test_explore_is_fullscreen_only(client, sample_route):
    html = client.get("/").get_data(as_text=True)
    assert 'class="explore-feed"' in html
    assert 'id="exploreFeed"' in html
    assert "Tracciato da Tester" in html
    assert f'href="/route_{sample_route}"' in html
    assert "window.EXPLORE_ROUTES" in html
    assert "Schermo intero" not in html
    assert "Vista griglia" not in html
    assert "Apri la via" not in html
    assert "explore-slide__open" not in html
    assert 'role="link"' in html
    assert "explore-slide__pills" in html
    assert '<span class="chip">6A</span>' in html

    # La vecchia query string non cambia più modalità di visualizzazione.
    assert client.get("/?fullscreen=1").get_data(as_text=True) == html


def test_explore_feed_is_centered_and_zoom_free(client, sample_route):
    html = client.get("/").get_data(as_text=True)
    assert "user-scalable=no" in html
    assert "maximum-scale=1" in html

    css = (Path(__file__).resolve().parents[1] / "static/css/home/explore.css").read_text(
        encoding="utf-8"
    )
    assert "object-fit: cover" in css
    assert "touch-action: none" in css
    assert "--explore-backdrop" in css


# --- Archivio ---------------------------------------------------------------


def test_archive_filters_preserve_values_and_show_iso_date(client, sample_route):
    html = client.get("/archive").get_data(as_text=True)
    assert "Via di prova" in html
    assert re.search(r'<time class="card-date" datetime="\d{4}-\d{2}-\d{2}">', html)

    empty = client.get("/archive?name=inesistente").get_data(as_text=True)
    assert "Nessun blocco trovato" in empty

    preserved = client.get("/archive?author=Tester&grade=6A&fuzzy=1").get_data(
        as_text=True
    )
    assert 'value="Tester"' in preserved
    assert 'value="6A" selected' in preserved
    assert 'name="fuzzy" value="1" checked' in preserved


def test_archive_fuzzy_search_matches_typos_and_accents(client, sample_user, sample_route):
    conn = global_values.get_connection()
    _add_route(conn, sample_user, "Parete della volpe")
    _add_route(conn, sample_user, "Città di Bologna")

    typo = client.get("/archive?name=violpe&fuzzy=1").get_data(as_text=True)
    assert "Parete della volpe" in typo
    assert "Via di prova" not in typo
    assert "Parete della volpe" not in client.get("/archive?name=violpe").get_data(
        as_text=True
    )

    accent = client.get("/archive?name=citta&fuzzy=1").get_data(as_text=True)
    assert "Città di Bologna" in accent


# --- Bete -------------------------------------------------------------------


def test_add_beta_requires_auth_and_validation(client, sample_user, sample_route):
    payload = {"route_id": sample_route, "title": "Sequenza", "body": "Prova"}

    assert client.post("/backend_add_beta", json=payload).status_code == 401

    token = auth.issue_token(sample_user)
    headers = {"X-Auth-Token": token}
    assert client.post("/backend_add_beta", json={"title": "x"}, headers=headers).status_code == 400
    assert (
        client.post(
            "/backend_add_beta",
            json={**payload, "route_id": 999},
            headers=headers,
        ).status_code
        == 404
    )

    sql_users.edit_user(
        global_values.get_connection(),
        sample_user,
        {"points": MIN_POINTS_TO_ADD_BETA},
    )
    response = client.post("/backend_add_beta", json=payload, headers=headers)
    assert response.status_code == 200
    assert len(response.get_json()["betas"]) == 1

    too_long = client.post(
        "/backend_add_beta",
        json={**payload, "body": "x" * 2001},
        headers=headers,
    )
    assert too_long.status_code == 400


def test_beta_edit_delete_are_author_only_and_idor_safe(
    client, sample_user, sample_route
):
    conn = global_values.get_connection()
    sql_users.add_user(conn, {"user_name": "Altro", "user_color": 0})
    author_token = auth.issue_token(sample_user)
    other_token = auth.issue_token("Altro")
    author_headers = {"X-Auth-Token": author_token}
    other_headers = {"X-Auth-Token": other_token}

    sql_betas.add_beta(conn, sample_route, {"title": "Beta A", "body": "Testo A"})
    beta_id = sql_betas.get_betas(conn, sample_route)[0]["beta_id"]

    other_route = _add_route(conn, "Altro", "Via dell'altro")
    sql_betas.add_beta(conn, other_route, {"title": "Beta B", "body": "Testo B"})
    other_beta_id = sql_betas.get_betas(conn, other_route)[0]["beta_id"]

    payload = {
        "route_id": sample_route,
        "beta_id": beta_id,
        "title": "Modificata",
        "body": "Nuovo testo",
    }
    assert client.post("/backend_edit_beta", json=payload, headers=other_headers).status_code == 403
    assert client.post("/backend_edit_beta", json=payload, headers=author_headers).status_code == 200
    assert sql_betas.get_beta(conn, beta_id)["title"] == "Modificata"

    # La beta dell'altra route non è modificabile passando la route propria.
    idor = {**payload, "beta_id": other_beta_id}
    assert client.post("/backend_edit_beta", json=idor, headers=author_headers).status_code == 404
    assert client.post("/backend_del_beta", json=idor, headers=author_headers).status_code == 404

    delete_payload = {"route_id": sample_route, "beta_id": beta_id}
    assert client.post("/backend_del_beta", json=delete_payload, headers=other_headers).status_code == 403
    response = client.post("/backend_del_beta", json=delete_payload, headers=author_headers)
    assert response.status_code == 200
    assert response.get_json()["betas"] == []


def test_view_page_exposes_beta_ui_to_author(client, sample_user, sample_route):
    conn = global_values.get_connection()
    sql_betas.add_beta(conn, sample_route, {"title": "Beta A", "body": "Testo A"})
    token = auth.issue_token(sample_user)

    anonymous = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert "Beta A" in anonymous
    assert 'id="betaForm"' not in anonymous
    assert "beta-edit" not in anonymous

    gated = client.get(
        f"/route_{sample_route}", headers={"X-Auth-Token": token}
    ).get_data(as_text=True)
    assert 'id="betaForm"' not in gated
    assert f"almeno <strong>{MIN_POINTS_TO_ADD_BETA}</strong> punti" in gated

    sql_users.edit_user(conn, sample_user, {"points": MIN_POINTS_TO_ADD_BETA})
    author = client.get(
        f"/route_{sample_route}", headers={"X-Auth-Token": token}
    ).get_data(as_text=True)
    assert 'id="betaForm"' in author
    assert "beta-edit" in author
    assert "window.API_URLS" in author


# --- Bottom nav -------------------------------------------------------------


def test_nav_is_present_and_contextual_on_every_section(client, sample_user, sample_route):
    token = auth.issue_token(sample_user)
    headers = {"X-Auth-Token": token}
    cases = (
        ("/", "Esplora"),
        ("/archive", "Archivio"),
        ("/use_condition", "Archivio"),
        (f"/route_{sample_route}", "Archivio"),
        ("/select_image", "Crea"),
        ("/profile", "Profilo"),
    )

    for path, expected_active in cases:
        html = client.get(path, headers=headers).get_data(as_text=True)
        assert 'class="bottom-nav"' in html, path
        labels = re.findall(r'<span class="nav-label">([^<]+)</span>', html)
        assert labels == ["Esplora", "Crea", "Archivio", "Profilo"], path
        active = re.findall(
            r'<a class="nav-item active"[^>]*>\s*<i[^>]*></i>\s*'
            r'<span class="nav-label">([^<]+)</span>',
            html,
        )
        assert expected_active in active, path
