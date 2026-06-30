#!/usr/bin/env python3
"""Probe research providers directly: key pools loaded? circuit-breaker muting?
what does a live call return?"""
import asyncio, sys, traceback
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from app.config import settings
from app.services.v4.research_collector import ResearchCollector
from app.services.v4 import provider_health
from app.services.v4.research.depth_profiles import DEPTH_PROFILES

# key pools loaded from settings
for attr in ("tavily_keys", "serper_keys", "exa_keys", "you_com_keys", "jina_keys",
             "searchapi_keys", "linkup_keys"):
    try:
        v = getattr(settings, attr, None)
        print(f"settings.{attr:16} = {len(v) if v else 0} key(s)")
    except Exception as e:
        print(f"settings.{attr:16} = ERR {e}")

print("\nNEWSAPI_KEY:", bool(getattr(settings, "NEWSAPI_KEY", None)),
      " NEWSDATA_API_KEY:", bool(getattr(settings, "NEWSDATA_API_KEY", None)),
      " GUARDIAN_API_KEY:", bool(getattr(settings, "GUARDIAN_API_KEY", None)))

# circuit breaker state
try:
    print("\n-- provider_health.is_healthy --")
    for p in ("tavily", "serper", "exa", "you_com", "jina", "newsapi", "newsdata", "guardian"):
        try:
            print(f"  {p:10} healthy={provider_health.is_healthy(p)}")
        except Exception as e:
            print(f"  {p:10} ERR {e}")
except Exception as e:
    print("provider_health err:", e)


async def main():
    rc = ResearchCollector()
    prof = DEPTH_PROFILES["deep"]
    from app.services.v4.research.recency import resolve_recency_window
    from datetime import date
    rec = resolve_recency_window(purpose="pitch_deck", user_query="drone delivery market", today=date.today())
    q = "drone delivery healthcare market size"
    for name, fn in (("tavily", rc._tavily), ("serper", rc._serper), ("exa", rc._exa),
                     ("you_com", rc._you_com), ("jina", rc._jina_reader_search)):
        try:
            if name in ("you_com", "jina"):
                res = await fn(q, profile=prof)
            else:
                res = await fn(q, recency=rec, profile=prof)
            print(f"\n[{name}] -> {len(res)} citations")
            for c in res[:2]:
                print(f"    • {getattr(c,'title','')[:60]}")
        except Exception as e:
            print(f"\n[{name}] EXCEPTION: {e!r}")
            traceback.print_exc()

asyncio.run(main())
