"""Verifiche del design system The Vertical Tactical."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "static"
TEMPLATES = ROOT / "templates"


def _css(name: str) -> str:
    """Legge un file CSS come testo."""

    return (STATIC / "css" / name).read_text(encoding="utf-8")


def test_palette_defines_complete_token_set():
    palette = _css("palette.css")
    for token in (
        "--surface-container-lowest:",
        "--surface-container-high:",
        "--on-primary:",
        "--secondary-dim:",
        "--on-secondary-container:",
        "--tertiary-fixed:",
        "--error-container:",
        "--radius-xl:",
        "--text-display-lg:",
        "--space-24:",
        "--shadow-warm:",
        "--user-color-8:",
    ):
        assert token in palette


def test_legacy_fonts_are_not_referenced():
    sources = [TEMPLATES / "base.html"]
    sources.extend((STATIC / "css").rglob("*.css"))
    for path in sources:
        text = path.read_text(encoding="utf-8")
        assert "Space Grotesk" not in text, path
        assert "Fredoka" not in text, path
        assert "Major Mono Display" not in text, path


def test_arimo_is_loaded_once():
    base = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    assert base.count("family=Arimo") == 1
    assert "filename='css/components.css'" in base


def test_button_variants_are_shared():
    components = _css("components.css")
    for selector in (".btn--primary", ".btn--secondary", ".btn--ghost", ".btn--danger"):
        assert selector in components
    assert (STATIC / "css" / "view.css").read_text(encoding="utf-8").count(".default-button") == 0


def test_route_view_stays_dark():
    view = _css("view.css")
    assert "#DCD3C8" not in view
    assert "background-color: #161616" not in view
    assert "route-hero__scrim" in view


def test_hold_colors_share_semantic_tokens():
    palette = _css("palette.css")
    holds = _css("holds.css")
    for token in ("--hold-start:", "--hold-middle:", "--hold-zone:", "--hold-top:"):
        assert token in palette
    assert "var(--hold-color" in holds


def test_error_page_uses_shared_layout(client):
    response = client.get("/route_999999")
    html = response.get_data(as_text=True)
    assert response.status_code == 404
    assert 'class="bottom-nav"' in html
    assert "Errore 404" in html


def test_transfer_code_script_is_served(client):
    assert client.get("/static/js/transfer_code.js").status_code == 200


def test_tab_pages_omit_page_title():
    for name in (
        "home/explore.html",
        "home/archive.html",
        "select_image.html",
        "create_route.html",
        "save_route.html",
    ):
        page = (TEMPLATES / name).read_text(encoding="utf-8")
        assert 'class="page-title"' not in page, name


def test_nav_icon_sits_one_text_height_above_label():
    nav = _css("bottom-nav.css")
    assert "height: 1.5rem" in nav
    assert "gap: 0em" in nav
    assert "line-height: 0" in nav
    assert "padding: var(--space-3) var(--space-2) var(--space-1)" in nav


def test_tab_top_spacing_comes_from_shell_only():
    body = _css("body.css")
    assert "padding: var(--space-3) var(--space-5)" in body
    assert ".page > :first-child" in body
    assert ".page > .route-hero:first-child" in _css("view.css")


def test_profile_stat_cells_stretch_equally():
    profile = (STATIC / "css" / "home" / "profile.css").read_text(encoding="utf-8")
    assert "grid-auto-rows: minmax(7rem, 1fr)" in profile
    assert "height: 100%" in profile
    assert ".stat-grid .cell-title" in profile
    assert ".stat-grid .panel + .panel" in profile
    assert "align-items: flex-start" in profile


def test_route_hero_is_full_bleed_and_actions_centered():
    view = _css("view.css")
    assert "width: 100vw" in view
    assert "margin-inline: calc(50% - 50vw)" in view
    assert 'button[name="completeRoute"]' in view
    html = (TEMPLATES / "view.html").read_text(encoding="utf-8")
    assert 'name="authorHolds" class="btn btn--secondary"' in html


def test_controls_group_is_shared():
    assert ".controls {" in _css("components.css")
    profile = (STATIC / "css" / "home" / "profile.css").read_text(encoding="utf-8")
    assert ".controls {" not in profile


def test_create_controls_share_row_and_form_fields_are_spaced():
    create = _css("create.css")
    assert ".controls--split" in create
    assert "#holdsForm .controls" in create
    assert "flex-wrap: nowrap" in create
    assert ".route-form" in create


def test_upload_page_keeps_readable_spacing():
    create = _css("create.css")
    html = (TEMPLATES / "select_image.html").read_text(encoding="utf-8")
    assert 'class="page narrow-page upload-page"' in html
    for selector in (
        ".upload-page .stepper",
        ".upload-page #uploadForm",
        ".upload-page .form-hint",
        ".upload-page .draft-grid",
        ".upload-page #imageInput:focus-visible",
    ):
        assert selector in create


def test_grade_badge_uses_grade_not_v_grade():
    for path in TEMPLATES.rglob("*.html"):
        assert "V-grade" not in path.read_text(encoding="utf-8"), path
    assert "<small>Grade</small>" in (TEMPLATES / "view.html").read_text(encoding="utf-8")


def test_route_view_allows_pinch_zoom():
    view = _css("view.css")
    assert ".route-hero #holdContainer" in view
    assert "touch-action: pan-y pinch-zoom" in view
    assert ".route-hero .hold" in view
    assert "touch-action: none" in _css("create.css")


def test_legend_keeps_two_separate_columns_on_mobile():
    components = _css("components.css")
    assert "grid-template-columns: repeat(2, minmax(0, 1fr))" in components
    assert ".legend-column__title" in components
    assert ".legend-column" in components
    html = (TEMPLATES / "view.html").read_text(encoding="utf-8")
    assert html.count('class="legend-column"') == 2
    assert ">Colori<" in html and ">Lettere<" in html


def test_admin_screens_share_the_visual_language():
    for name in (
        "admin/claims.html",
        "admin/claim.html",
        "admin/claim_decision.html",
        "admin/users.html",
    ):
        page = (TEMPLATES / name).read_text(encoding="utf-8")
        assert 'class="page narrow-page admin-page"' in page, name
        assert 'class="page-title"' not in page, name
        assert '<h1 class="visually-hidden">' in page, name
        assert "css/admin.css" in page, name


def test_admin_status_labels_are_localized_and_colored():
    macro = (TEMPLATES / "admin" / "partials" / "_macros.html").read_text(encoding="utf-8")
    for label in ("In attesa", "Approvata", "Rifiutata", "Utilizzata"):
        assert label in macro
    admin = _css("admin.css")
    for status in ("pending", "approved", "rejected", "redeemed"):
        assert f".status-chip--{status}" in admin


def test_profile_admin_shortcut_is_a_filled_button_with_room_around_it():
    profile = (TEMPLATES / "home" / "profile.html").read_text(encoding="utf-8")
    assert 'class="btn btn--secondary profile-admin-link"' in profile
    assert "btn btn--ghost" not in profile.split("{% if is_admin %}")[1]
    css = (STATIC / "css" / "home" / "profile.css").read_text(encoding="utf-8")
    assert ".profile-admin-link {" in css
    assert "margin-top: var(--space-3)" in css
    assert ".profile-color-selector:hover" in css


def test_second_admin_shortcut_is_distinct_but_matches_the_first():
    profile = (TEMPLATES / "home" / "profile.html").read_text(encoding="utf-8")
    assert 'class="btn profile-admin-link profile-admin-link--users"' in profile
    assert "Gestione utenti" in profile
    assert "url_for('admin_users')" in profile
    shortcut = profile.split("profile-admin-link--users")[1]
    assert shortcut.count('<i class="fa-solid fa-shield-halved"') == 1
    assert shortcut.count('<i class="fa-solid fa-arrow-right"') == 1
    css = (STATIC / "css" / "home" / "profile.css").read_text(encoding="utf-8")
    assert ".profile-admin-link--users {" in css
    assert "background: var(--tertiary-container)" in css
    assert "color: var(--on-tertiary-container)" in css


def test_user_management_form_uses_admin_visual_language():
    page = (TEMPLATES / "admin" / "users.html").read_text(encoding="utf-8")
    assert 'class="panel dossier"' in page
    assert 'class="merge-form"' in page
    assert 'name="confirm" value="1"' in page
    assert 'class="btn btn--danger"' in page
    assert "Per cambiare nome" in page
    assert "btn btn--secondary" not in page
    css = _css("admin.css")
    for rule in (".merge-form {", ".merge-form select", ".merge-warning", ".merge-form > .btn"):
        assert rule in css


def test_admin_recovery_code_can_be_copied():
    decision = (TEMPLATES / "admin" / "claim_decision.html").read_text(encoding="utf-8")
    assert 'id="claimCode"' in decision
    assert 'id="copyAdminCode"' in decision
    script = (STATIC / "js" / "transfer_code.js").read_text(encoding="utf-8")
    assert "copyAdminCode" in script
    assert "claimCode" in script


def test_admin_author_field_is_visually_distinct():
    create = (TEMPLATES / "save_route.html").read_text(encoding="utf-8")
    assert 'class="field field--admin"' in create
    assert 'id="routeAuthor"' in create
    assert "admin-field__label" in _css("create.css")


def test_transfer_code_page_matches_admin_result_language():
    transfer = (TEMPLATES / "transfer_code.html").read_text(encoding="utf-8")
    assert "css/transfer.css" in transfer
    assert "transfer-result" in transfer
    assert 'class="visually-hidden"' in transfer
    assert 'id="transferCode"' in transfer
    assert 'id="copyTransferCode"' in transfer
    css = (STATIC / "css" / "transfer.css").read_text(encoding="utf-8")
    for rule in (
        ".transfer-page > .transfer-head",
        ".transfer-result__mark",
        ".transfer-result .transfer-code",
        ".transfer-result .btn",
    ):
        assert rule in css


def test_copy_button_keeps_icon_when_label_changes():
    script = (STATIC / "js" / "transfer_code.js").read_text(encoding="utf-8")
    assert "button.querySelector('.btn__label')" in script
    for name in ("transfer_code.html", "admin/claim_decision.html"):
        assert 'class="btn__label" aria-live="polite"' in (
            TEMPLATES / name
        ).read_text(encoding="utf-8")


def test_profile_username_is_read_only():
    profile = (TEMPLATES / "home" / "profile.html").read_text(encoding="utf-8")
    assert "Aggiorna nome" not in profile
    assert 'name="username-input"' not in profile
    assert 'class="username-value"' in profile
    css = (STATIC / "css" / "home" / "profile.css").read_text(encoding="utf-8")
    assert ".username-value {" in css
