"""Find the Synth AI deck in the database and extract its HTML artifact."""
import asyncio
import os
import json
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()


async def main():
    uri = os.getenv("MONGODB_URI") or os.getenv("COSMOS_CONNECTION_STRING") or os.getenv("DATABASE_URL")
    if not uri:
        print("NO DB URI FOUND in .env")
        # Try to find it
        for key in sorted(os.environ.keys()):
            if "mongo" in key.lower() or "cosmos" in key.lower() or "database" in key.lower():
                print(f"  {key} = {os.environ[key][:40]}...")
        return

    client = AsyncIOMotorClient(uri)
    db_name = os.getenv("MONGODB_DATABASE", "barise_auth_db")
    db = client[db_name]
    print(f"Connected to: {db_name}")

    # Find all presentations
    cursor = db.presentations.find(
        {},
        {"title": 1, "_id": 1, "mode": 1, "slide_count": 1, "created_at": 1}
    ).sort("created_at", -1).limit(20)
    docs = await cursor.to_list(20)
    print(f"\nFound {len(docs)} presentations:")
    for d in docs:
        title = str(d.get("title", ""))[:60]
        print(f"  {d['_id']} | {title} | mode={d.get('mode')} | slides={d.get('slide_count')}")

    if not docs:
        print("No presentations found.")
        return

    # Look for Synth AI specifically
    synth_doc = None
    for d in docs:
        title = str(d.get("title", "")).lower()
        if "synth" in title or "ai models fail" in title or "inference" in title:
            synth_doc = d
            break

    if not synth_doc:
        print("\nNo 'Synth' deck found. Using most recent deck.")
        synth_doc = docs[0]

    project_id = str(synth_doc["_id"])
    print(f"\nTarget deck: {synth_doc.get('title')} (id={project_id})")

    # Get its slides
    slide_cursor = db.slides.find(
        {"$or": [{"project_id": project_id}, {"presentation_id": project_id}]}
    ).sort("index", 1)
    slides = await slide_cursor.to_list(50)
    print(f"Found {len(slides)} slides")

    if not slides:
        print("No slides found for this deck.")
        return

    # Check first slide for compiled HTML
    s0 = slides[0]
    print(f"\nSlide 0 keys: {list(s0.keys())[:30]}")
    
    # Check for artifacts
    artifacts = s0.get("artifacts")
    if artifacts:
        print(f"Has artifacts: {list(artifacts.keys())}")
        html_css_js = artifacts.get("html_css_js")
        if html_css_js:
            print(f"Has html_css_js: {list(html_css_js.keys())}")
            html = html_css_js.get("html", "")
            css = html_css_js.get("css", "")
            print(f"HTML length: {len(html)}")
            print(f"CSS length: {len(css)}")
            # Save it
            with open("synth_ai_slide0.html", "w", encoding="utf-8") as f:
                f.write(f"<!DOCTYPE html><html><head><style>{css}</style></head><body>{html}</body></html>")
            print("Saved to synth_ai_slide0.html")
    else:
        print("NO artifacts field on slide")
        # Check what fields exist that might have the HTML
        for key in sorted(s0.keys()):
            val = s0.get(key)
            if isinstance(val, str) and len(val) > 200:
                print(f"  Long string field: {key} ({len(val)} chars)")
            elif isinstance(val, dict) and len(str(val)) > 500:
                print(f"  Large dict field: {key} (keys: {list(val.keys())[:10]})")


asyncio.run(main())
