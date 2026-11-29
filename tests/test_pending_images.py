"""Test della tabella delle immagini non finalizzate."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from scripts.database_sql import sql_pending


def _old_iso(days: int = 10) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def test_add_and_get_drafts(conn, sample_user):
    draft = sql_pending.add(conn, sample_user, "static/attesa.jpg")

    assert draft["draft_id"] >= 1
    assert draft["author"] == sample_user
    assert draft["image_url"] == "static/attesa.jpg"
    assert sql_pending.get_by_id(conn, draft["draft_id"]) == draft
    assert sql_pending.get_by_url(conn, "static/attesa.jpg") == draft
    assert sql_pending.get_for_author(conn, sample_user) == [draft]
    assert sql_pending.get_for_author(conn, "AltroUtente") == []


def test_add_validates_fields_and_rejects_duplicate_urls(conn, sample_user):
    with pytest.raises(ValueError):
        sql_pending.add(conn, "", "static/a.jpg")
    with pytest.raises(ValueError):
        sql_pending.add(conn, sample_user, "")

    sql_pending.add(conn, sample_user, "static/a.jpg")
    with pytest.raises(ValueError):
        sql_pending.add(conn, sample_user, "static/a.jpg")


def test_touch_refreshes_created_at(conn, sample_user):
    draft = sql_pending.add(conn, sample_user, "static/attesa.jpg")
    old = _old_iso()
    conn.cursor().execute(
        "UPDATE pending_images SET created_at = ? WHERE draft_id = ?",
        (old, draft["draft_id"]),
    )
    conn.commit()
    assert sql_pending.get_by_id(conn, draft["draft_id"])["created_at"] == old

    sql_pending.touch(conn, draft["draft_id"])
    assert sql_pending.get_by_id(conn, draft["draft_id"])["created_at"] != old


def test_delete_and_delete_by_url(conn, sample_user):
    first = sql_pending.add(conn, sample_user, "static/a.jpg")
    second = sql_pending.add(conn, sample_user, "static/b.jpg")

    sql_pending.delete(conn, first["draft_id"])
    assert sql_pending.get_by_id(conn, first["draft_id"]) is None

    sql_pending.delete_by_url(conn, "static/b.jpg")
    assert sql_pending.get_by_id(conn, second["draft_id"]) is None
