"""Physical Media Corner: the per-round Markdown write-up on disc editions."""
from datetime import date

import pytest

from app.models import Round, RoundStatus
from tests import factories as f


@pytest.fixture
def world(db):
    ann = f.make_participant(db, "Ann", joined_round=1)
    heat = f.make_movie(db, "Heat", runtime=170, year=1995)

    r1 = f.make_round(db, 1, [ann], status=RoundStatus.CLOSED,
                      started_on=date(2024, 1, 1), discussed_on=date(2024, 2, 1))
    f.make_pick(db, r1, ann, heat)
    r2 = f.make_round(db, 2, [ann], started_on=date(2024, 2, 2))
    f.make_pick(db, r2, ann, heat)
    db.commit()
    return {"r1": r1, "r2": r2}


def _corner(db, number):
    db.expire_all()
    return db.query(Round).filter_by(number=number).one().physical_media_corner


def test_current_round_invites_a_corner_when_there_is_none(client, world):
    body = client.get("/").text
    assert "Add Physical Media Corner" in body
    assert "/rounds/2/physical-media-corner/edit?next=/" in body


def test_corner_sits_between_the_stats_and_the_films(client, db, world):
    world["r2"].physical_media_corner = "Criterion **4K**."
    db.commit()
    body = client.get("/").text
    assert body.index("stat-grid") < body.index("Physical Media Corner") < body.index("table-wrap")


def test_saved_corner_renders_markdown_with_an_edit_button(client, db, world):
    world["r2"].physical_media_corner = "## Heat\n\nCriterion **4K**."
    db.commit()
    body = client.get("/").text
    assert "<h2>Heat</h2>" in body
    assert "<strong>4K</strong>" in body
    assert "Add Physical Media Corner" not in body
    assert ">Edit</a>" in body


def test_corner_is_collapsed_until_expanded(client, db, world):
    world["r2"].physical_media_corner = "Criterion **4K**."
    db.commit()
    body = client.get("/").text
    assert '<details class="panel corner-panel">' in body
    assert "corner-toggle" in body


def test_raw_html_is_escaped(client, db, world):
    world["r2"].physical_media_corner = "<script>alert(1)</script>"
    db.commit()
    body = client.get("/").text
    assert "<script>alert(1)</script>" not in body
    assert "&lt;script&gt;" in body


def test_past_round_shows_its_own_corner(client, db, world):
    world["r1"].physical_media_corner = "Arrow Blu-ray."
    db.commit()
    assert "Arrow Blu-ray." in client.get("/rounds/1").text
    assert "Arrow Blu-ray." not in client.get("/").text
    assert "/rounds/1/physical-media-corner/edit?next=/rounds/1" in client.get("/rounds/1").text


def test_form_is_prefilled_with_the_markdown_source(client, db, world):
    world["r2"].physical_media_corner = "Criterion **4K**."
    db.commit()
    form = client.get("/rounds/2/physical-media-corner/edit?next=/").text
    assert "Criterion **4K**." in form
    assert 'name="next" value="/"' in form


def test_saving_returns_to_where_the_edit_started(client, db, world):
    resp = client.post(
        "/rounds/2/physical-media-corner",
        data={"body": "  Criterion 4K.  ", "next": "/"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/"
    assert _corner(db, 2) == "Criterion 4K."


def test_saving_an_empty_box_clears_it(client, db, world):
    world["r2"].physical_media_corner = "Something."
    db.commit()
    client.post("/rounds/2/physical-media-corner", data={"body": "   ", "next": "/"})
    assert _corner(db, 2) is None


def test_an_offsite_next_falls_back_to_the_round(client, world):
    resp = client.post(
        "/rounds/1/physical-media-corner",
        data={"body": "x", "next": "//evil.example"},
        follow_redirects=False,
    )
    assert resp.headers["location"] == "/rounds/1"


def test_editing_round_details_leaves_the_corner_alone(client, db, world):
    world["r2"].physical_media_corner = "Keep me."
    db.commit()
    client.post(
        f"/admin/rounds/{world['r2'].id}",
        data={"started_on": "2024-02-02", "status": "open", "notes": "n"},
    )
    assert _corner(db, 2) == "Keep me."


def test_an_unknown_round_is_a_404(client, world):
    assert client.get("/rounds/99/physical-media-corner/edit").status_code == 404
    assert client.post("/rounds/99/physical-media-corner", data={"body": "x"}).status_code == 404
