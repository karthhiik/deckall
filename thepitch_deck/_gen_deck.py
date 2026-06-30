"""Trigger a fresh premium deck to validate the font fix (deck-wide) + P2
constraint-frame placement, end to end. Prints project_id + polls slides."""
import requests, json, time

BASE = "http://localhost:8003"
payload = {
    "mode": "premium",
    "input_method": "prompt",
    "premium_prompt_input": {
        "prompt": (
            "Nimbus is an observability platform for LLM applications. We help "
            "engineering teams debug AI agents and multi-step workflows with "
            "deterministic, replayable traces. Target customers are mid-market and "
            "enterprise software teams shipping AI features. We charge per-seat "
            "plus usage. Projected $12M ARR within 18 months at 85% gross margin. "
            "Founders are ex-Datadog and ex-OpenAI engineers. Raising a seed round "
            "to expand the platform and go to market."
        ),
        "slide_count": 12,
    },
}
print("POST /api/v4/generate ...")
r = requests.post(f"{BASE}/api/v4/generate", json=payload, timeout=600)
print("status:", r.status_code)
try:
    data = r.json()
except Exception:
    print(r.text[:500]); raise SystemExit(1)
print(json.dumps({k: data.get(k) for k in ("project_id", "id", "generation_state", "status", "detail")}, indent=2))
pid = data.get("project_id") or data.get("id")
if not pid:
    print("FULL RESPONSE:", json.dumps(data)[:1500]); raise SystemExit(1)
print("project_id:", pid)
# Poll slides
for i in range(120):
    time.sleep(5)
    try:
        s = requests.get(f"{BASE}/api/v4/projects/{pid}/slides", timeout=20).json()
        slides = s.get("slides") or []
        gen = (s.get("project") or {}).get("generation_state")
        if slides:
            dt = (s.get("project") or {}).get("design_tokens") or {}
            fonts = dt.get("fonts") or {}
            print(f"[{i}] slides={len(slides)} state={gen} heading_font={fonts.get('heading')}")
            if len(slides) >= 10 or gen in ("completed", "COMPLETED"):
                print("\nDONE pid=", pid)
                print("open: http://localhost:8080/editor/" + pid)
                break
        else:
            print(f"[{i}] no slides yet, state={gen}")
    except Exception as e:
        print(f"[{i}] poll error: {str(e)[:120]}")
