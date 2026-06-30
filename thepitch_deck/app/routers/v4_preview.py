"""
V4 Preview Route — serves the compiled premium HTML for live preview in the editor.

GET /api/v4/projects/{project_id}/preview
Returns the full deck as self-contained HTML (the same quality as the Synth AI deck).
"""

from fastapi import APIRouter, Depends, HTTPException, Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database import get_db
from app.dependencies import optional_auth

router = APIRouter(prefix="/api/v4", tags=["V4 Preview"])


@router.get("/projects/{project_id}/engine.html")
async def get_engine_deck_html(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> Response:
    """Render the full premium deck via the engine assembly line (engine_deck_renderer):
    render_tokens + advanced_dataviz + color_science + emotional_design + layout."""
    project = await db.presentations.find_one(
        {"_id": project_id},
        {"company_name": 1, "title": 1, "design_tokens": 1},
    )
    if not project:
        raise HTTPException(status_code=404, detail="project not found")

    design_tokens = project.get("design_tokens") or {}
    cursor = db.slides.find(
        {"$or": [{"project_id": project_id}, {"presentation_id": project_id}]}
    ).sort("index", 1)
    docs = await cursor.to_list(length=200)
    if not docs:
        raise HTTPException(status_code=404, detail="no slides found")

    from app.services.v4.render_tokens import resolve_render_tokens
    from app.services.v4.rendering_engine.engine_deck_renderer import render_engine_deck

    slides: list[dict] = []
    for d in docs:
        rt = d.get("render_tokens")
        if not rt:
            try:
                rt = resolve_render_tokens(
                    layout_params=d.get("layout_params"),
                    design_tokens=design_tokens,
                    intent=d.get("intent") or "",
                )
            except Exception:  # noqa: BLE001
                rt = None
        slides.append({
            "index": d.get("index", 0),
            "intent": d.get("intent", ""),
            "layout": d.get("layout", ""),
            "headline": d.get("headline", ""),
            "subheadline": d.get("subheadline", ""),
            "body": d.get("body", ""),
            "bullets": d.get("bullets", []),
            "stat_blocks": d.get("stat_blocks", []),
            "comparison": d.get("comparison"),
            "chart": d.get("chart"),
            "timeline": d.get("timeline"),
            "table": d.get("table"),
            "layout_params": d.get("layout_params") or {},
            "render_tokens": rt or {},
        })

    try:
        html = render_engine_deck(
            slides=slides,
            design_tokens=design_tokens,
            company_name=project.get("company_name") or project.get("title", ""),
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"engine render failed: {str(e)[:200]}")

    return Response(content=html, media_type="text/html",
                    headers={"Cache-Control": "no-cache", "Access-Control-Allow-Origin": "*"})


@router.get("/projects/{project_id}/preview")
async def get_deck_preview_html(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> Response:
    """Return the full premium HTML deck for iframe rendering in the editor."""
    project = await db.presentations.find_one(
        {"_id": project_id},
        {
            "user_id": 1,
            "title": 1,
            "mode": 1,
            "company_name": 1,
            "industry": 1,
            "compiled_slides": 1,
            "design_tokens": 1,
            "slide_count": 1,
        },
    )
    if not project:
        raise HTTPException(status_code=404, detail="project not found")

    compiled_slides = project.get("compiled_slides") or []
    if not compiled_slides:
        # Fall back to reading from slides collection
        cursor = db.slides.find(
            {"$or": [{"project_id": project_id}, {"presentation_id": project_id}]}
        ).sort("index", 1)
        raw_slides = await cursor.to_list(length=200)
        if not raw_slides:
            raise HTTPException(status_code=404, detail="no slides found")
        # Convert raw slides to the shape premium_renderer expects
        compiled_slides = []
        for s in raw_slides:
            compiled_slides.append({
                "intent": s.get("intent", ""),
                "headline": s.get("headline", ""),
                "subheadline": s.get("subheadline", ""),
                "body": s.get("body", ""),
                "bullets": s.get("bullets", []),
                "stat_blocks": s.get("stat_blocks", []),
                "chart": s.get("chart"),
                "table": s.get("table"),
                "timeline": s.get("timeline"),
                "comparison": s.get("comparison"),
                "diagram": s.get("diagram"),
                "quote": s.get("quote"),
                "team_members": s.get("team_members", []),
                "image_url": s.get("image_url"),
                "layout": s.get("layout"),
                "layout_params": s.get("layout_params", {}),
            })

    try:
        from app.services.v4.rendering_engine.premium_renderer import render_premium_deck

        html = render_premium_deck(
            slides=compiled_slides,
            company_name=project.get("company_name") or project.get("title", ""),
            industry=project.get("industry") or "",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"render failed: {str(e)[:200]}")

    return Response(
        content=html,
        media_type="text/html",
        headers={
            "Cache-Control": "no-cache",
            "Access-Control-Allow-Origin": "*",
        },
    )
