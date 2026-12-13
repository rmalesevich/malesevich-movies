"""Physical Media Corner: the per-round write-up on the disc editions watched.

It is shown inline on the current round and on each round's page; this router
only owns the editor and the save. Both return to wherever the edit started
(``next``), so editing from the current round lands back on the current round.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Round
from app.routers.admin import _safe_next
from app.templating import flash, render

router = APIRouter(prefix="/rounds")


def _redirect(url: str) -> RedirectResponse:
    # 303 so the browser turns the POST into a GET.
    return RedirectResponse(url, status_code=303)


def _get_round(db: Session, number: int) -> Round:
    round_ = db.scalar(select(Round).where(Round.number == number))
    if round_ is None:
        raise HTTPException(status_code=404, detail=f"Round {number} not found")
    return round_


@router.get("/{number}/physical-media-corner/edit")
def corner_form(
    number: int,
    request: Request,
    next: str | None = None,
    db: Session = Depends(get_db),
):
    round_ = _get_round(db, number)
    back = _safe_next(next, f"/rounds/{round_.number}")
    return render(
        request,
        "physical_media_corner_edit.html",
        {
            # Keep the nav tab of the page the edit started from lit.
            "nav": "current" if back == "/" else "rounds",
            "round": round_,
            "next": back,
        },
    )


@router.post("/{number}/physical-media-corner")
def save_corner(
    number: int,
    request: Request,
    body: str = Form(""),
    next: str = Form(""),
    db: Session = Depends(get_db),
):
    round_ = _get_round(db, number)
    # A blank box clears it, so "has a corner" stays honest - same rule as
    # film notes.
    round_.physical_media_corner = (body or "").strip() or None
    db.commit()

    if round_.physical_media_corner is None:
        flash(request, f"Cleared the Physical Media Corner for round {round_.number}.")
    else:
        flash(request, f"Saved the Physical Media Corner for round {round_.number}.")
    return _redirect(_safe_next(next, f"/rounds/{round_.number}"))
