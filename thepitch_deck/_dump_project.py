#!/usr/bin/env python3
"""Dump a project's compiled slides from Mongo to JSON so we can re-render
locally (latest renderer code) without restarting the backend each iteration."""
import asyncio, json, sys
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from app.config import settings

PID = sys.argv[1] if len(sys.argv) > 1 else "6a3c3ec070bdd01bd9513af8"


async def main():
    from motor.motor_asyncio import AsyncIOMotorClient
    uri = settings.MONGODB_URI
    dbname = settings.MONGODB_DB_NAME
    cli = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=8000)
    db = cli[dbname]
    print(f"db={dbname}")
    docs = await db.slides.find({
        "$or": [{"project_id": PID}, {"presentation_id": PID}]
    }).sort("index", 1).to_list(length=200)
    proj = await db.projects.find_one({"_id": PID}) or await db.v4_projects.find_one({"_id": PID})
    out = ROOT / "qa_outputs" / f"{PID}_slides.json"
    out.write_text(json.dumps(docs, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"dumped {len(docs)} slides -> {out}")
    # quick content audit
    for i, s in enumerate(docs):
        ch = s.get("chart")
        print(f"  slide {i+1:02d} intent={str(s.get('intent'))[:14]:14} "
              f"chart={'Y-'+str(ch.get('type')) if isinstance(ch,dict) else 'n':8} "
              f"stats={len(s.get('stat_blocks') or [])} "
              f"bullets={len(s.get('bullets') or [])} "
              f"timeline={'y' if s.get('timeline') else 'n'} cmp={'y' if s.get('comparison') else 'n'} "
              f"diagram={'y' if s.get('diagram') else 'n'} table={'y' if s.get('table') else 'n'}")

asyncio.run(main())
