"""Quick test of research pipeline with fixed depth profiles."""
import asyncio
import sys
import time
sys.path.insert(0, ".")

async def test_research():
    from app.services.v4.research_collector import ResearchCollector
    
    collector = ResearchCollector()
    
    print("\n[TEST] Research collection with NewsAPI + NewsData + Free fallback...")
    start = time.time()
    
    packet = await collector.collect(
        query="AI-powered pitch deck generation SaaS startup market analysis",
        industry="saas",
        company_name="BariseDeck",
        mode="standard",
        purpose="pitch_deck",
    )
    
    elapsed = time.time() - start
    
    print(f"\n{'='*60}")
    print(f"RESEARCH RESULTS ({elapsed:.1f}s)")
    print(f"{'='*60}")
    print(f"Web citations: {len(packet.citations)}")
    print(f"News citations: {len(packet.news_citations)}")
    print(f"Cache hit: {packet.cache_hit}")
    print(f"Duration: {packet.duration_ms}ms")
    
    if packet.provider_summary:
        print(f"\nProvider Summary:")
        for provider, stats in packet.provider_summary.items():
            print(f"  {provider}: {stats.get('status')} ({stats.get('citation_count', 0)} citations)")
    
    print(f"\nTop Citations:")
    for i, c in enumerate(packet.top_citations(5)):
        print(f"  {i+1}. [{c.source}] {c.title[:60]}...")
        print(f"     {c.url[:70]}")
    
    await collector.close()
    print(f"\n✅ Research pipeline working!")

if __name__ == "__main__":
    asyncio.run(test_research())
