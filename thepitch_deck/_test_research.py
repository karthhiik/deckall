"""Live research run with the updated keys."""
import sys, os, asyncio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.research_collector import ResearchCollector
from app.services.v4.research.depth_profiles import DEPTH_PROFILES

async def main():
    c = ResearchCollector()
    pkt = await c.collect(query="enterprise digital payments platform growth 2026",
                          industry="fintech", company_name="PayPal", mode="premium")
    await c.close()
    print("citations:", len(pkt.citations), "news:", len(pkt.news_citations))
    print("financial keys:", list(pkt.financial_data.keys()))
    print("social:", list(pkt.social_signals.keys()))
    extracted = sum(1 for c in pkt.citations if c.raw.get("full_content"))
    print("citations with extracted full content:", extracted)
    macro = await c.macro_context()
    print("macro (FRED):", macro)
    print("provider_summary:")
    for name, s in (pkt.provider_summary or {}).items():
        print(f"  {name:12} {s.get('status'):6} count={s.get('citation_count')} {s.get('latency_ms')}ms {s.get('failure_reason','')[:60]}")
    print("\nTop 5 citations:")
    for cit in pkt.top_citations(5):
        print(f"  [{cit.source}] {cit.title[:70]} (auth={cit.source_authority:.2f} fresh={cit.freshness:.2f})")

asyncio.run(main())
