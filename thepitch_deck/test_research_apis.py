"""Quick API health check - identify dead/alive research providers."""
import asyncio
import sys
import time
sys.path.insert(0, ".")

from app.config import settings

async def test_apis():
    import httpx
    
    results = {}
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        
        # 1. TAVILY
        print("\n[1] TAVILY...")
        keys = settings.tavily_keys
        if not keys:
            results["tavily"] = "NO KEYS"
        else:
            try:
                r = await client.post(
                    "https://api.tavily.com/search",
                    json={"query": "test", "search_depth": "basic", "max_results": 1},
                    headers={"Authorization": f"Bearer {keys[0]}"}
                )
                if r.status_code == 200:
                    results["tavily"] = f"✅ OK ({len(keys)} keys)"
                else:
                    results["tavily"] = f"❌ {r.status_code}: {r.text[:100]}"
            except Exception as e:
                results["tavily"] = f"❌ {str(e)[:80]}"
        
        # 2. SERPER
        print("[2] SERPER...")
        keys = settings.serper_keys
        if not keys:
            results["serper"] = "NO KEYS"
        else:
            try:
                r = await client.post(
                    "https://google.serper.dev/search",
                    json={"q": "test", "num": 1},
                    headers={"X-API-KEY": keys[0]}
                )
                if r.status_code == 200:
                    results["serper"] = f"✅ OK ({len(keys)} keys)"
                else:
                    results["serper"] = f"❌ {r.status_code}: {r.text[:100]}"
            except Exception as e:
                results["serper"] = f"❌ {str(e)[:80]}"
        
        # 3. EXA
        print("[3] EXA...")
        keys = settings.exa_keys
        if not keys:
            results["exa"] = "NO KEYS"
        else:
            try:
                r = await client.post(
                    "https://api.exa.ai/search",
                    json={"query": "test", "numResults": 1, "useAutoprompt": True},
                    headers={"x-api-key": keys[0]}
                )
                if r.status_code == 200:
                    results["exa"] = f"✅ OK ({len(keys)} keys)"
                else:
                    results["exa"] = f"❌ {r.status_code}: {r.text[:100]}"
            except Exception as e:
                results["exa"] = f"❌ {str(e)[:80]}"
        
        # 4. YOU.COM
        print("[4] YOU.COM...")
        keys = settings.you_com_keys
        if not keys:
            results["you.com"] = "NO KEYS"
        else:
            try:
                # You.com uses SDK, test direct endpoint
                r = await client.get(
                    f"https://api.ydc-index.io/search?query=test",
                    headers={"X-API-Key": keys[0]}
                )
                if r.status_code == 200:
                    results["you.com"] = f"✅ OK ({len(keys)} keys)"
                else:
                    results["you.com"] = f"❌ {r.status_code}: {r.text[:100]}"
            except Exception as e:
                results["you.com"] = f"❌ {str(e)[:80]}"
        
        # 5. JINA
        print("[5] JINA...")
        keys = settings.jina_keys
        if not keys:
            results["jina"] = "NO KEYS"
        else:
            try:
                r = await client.get(
                    "https://s.jina.ai/test",
                    headers={"Authorization": f"Bearer {keys[0]}", "Accept": "application/json"}
                )
                if r.status_code == 200:
                    results["jina"] = f"✅ OK ({len(keys)} keys)"
                else:
                    results["jina"] = f"❌ {r.status_code}: {r.text[:100]}"
            except Exception as e:
                results["jina"] = f"❌ {str(e)[:80]}"
        
        # 6. NEWSAPI
        print("[6] NEWSAPI...")
        key = settings.NEWSAPI_KEY
        if not key:
            results["newsapi"] = "NO KEY"
        else:
            try:
                r = await client.get(
                    f"https://newsapi.org/v2/everything?q=test&pageSize=1&apiKey={key}"
                )
                if r.status_code == 200:
                    results["newsapi"] = "✅ OK"
                elif r.status_code == 426:
                    results["newsapi"] = "❌ 426 - Upgrade Required (free tier exhausted)"
                else:
                    results["newsapi"] = f"❌ {r.status_code}: {r.text[:100]}"
            except Exception as e:
                results["newsapi"] = f"❌ {str(e)[:80]}"
        
        # 7. NEWSDATA
        print("[7] NEWSDATA...")
        key = settings.NEWSDATA_API_KEY
        if not key:
            results["newsdata"] = "NO KEY"
        else:
            try:
                r = await client.get(
                    f"https://newsdata.io/api/1/news?apikey={key}&q=test&size=1"
                )
                if r.status_code == 200:
                    results["newsdata"] = "✅ OK"
                else:
                    results["newsdata"] = f"❌ {r.status_code}: {r.text[:100]}"
            except Exception as e:
                results["newsdata"] = f"❌ {str(e)[:80]}"
        
        # 8. GUARDIAN
        print("[8] GUARDIAN...")
        key = settings.GUARDIAN_API_KEY
        if not key:
            results["guardian"] = "NO KEY"
        else:
            try:
                r = await client.get(
                    f"https://content.guardianapis.com/search?q=test&api-key={key}&page-size=1"
                )
                if r.status_code == 200:
                    results["guardian"] = "✅ OK"
                else:
                    results["guardian"] = f"❌ {r.status_code}: {r.text[:100]}"
            except Exception as e:
                results["guardian"] = f"❌ {str(e)[:80]}"
        
        # 9. GITHUB
        print("[9] GITHUB...")
        token = settings.GITHUB_TOKEN
        if not token:
            results["github"] = "NO TOKEN"
        else:
            try:
                r = await client.get(
                    "https://api.github.com/search/repositories?q=test&per_page=1",
                    headers={"Authorization": f"Bearer {token}"}
                )
                if r.status_code == 200:
                    results["github"] = "✅ OK"
                else:
                    results["github"] = f"❌ {r.status_code}: {r.text[:100]}"
            except Exception as e:
                results["github"] = f"❌ {str(e)[:80]}"
        
        # 10. REDDIT
        print("[10] REDDIT...")
        client_id = settings.REDDIT_CLIENT_ID
        client_secret = settings.REDDIT_CLIENT_SECRET
        if not client_id or not client_secret:
            results["reddit"] = "NO CREDENTIALS"
        else:
            results["reddit"] = "⚠️ Requires OAuth - skipping test"
    
    # Summary
    print("\n" + "="*60)
    print("RESEARCH API STATUS REPORT")
    print("="*60)
    
    alive = []
    dead = []
    no_keys = []
    
    for api, status in results.items():
        print(f"{api:15} → {status}")
        if "✅" in status:
            alive.append(api)
        elif "NO KEY" in status or "NO CREDENTIALS" in status:
            no_keys.append(api)
        else:
            dead.append(api)
    
    print("\n" + "-"*60)
    print(f"ALIVE: {', '.join(alive) if alive else 'NONE'}")
    print(f"DEAD:  {', '.join(dead) if dead else 'NONE'}")
    print(f"NO KEYS: {', '.join(no_keys) if no_keys else 'NONE'}")
    print("-"*60)
    
    return results

if __name__ == "__main__":
    asyncio.run(test_apis())
