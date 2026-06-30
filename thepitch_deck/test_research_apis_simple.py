"""Quick standalone API health check - no app dependencies."""
import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env
env_path = Path(__file__).parent / ".env"
load_dotenv(env_path)

async def test_apis():
    import httpx
    
    results = {}
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        
        # 1. TAVILY
        print("\n[1] TAVILY...")
        key = os.getenv("TAVILY_API_KEY", "")
        if not key:
            results["tavily"] = "NO KEY"
        else:
            try:
                r = await client.post(
                    "https://api.tavily.com/search",
                    json={"query": "test", "search_depth": "basic", "max_results": 1},
                    headers={"Authorization": f"Bearer {key}"}
                )
                if r.status_code == 200:
                    results["tavily"] = "✅ OK"
                else:
                    results["tavily"] = f"❌ {r.status_code}: {r.text[:80]}"
            except Exception as e:
                results["tavily"] = f"❌ {str(e)[:60]}"
        
        # 2. SERPER
        print("[2] SERPER...")
        key = os.getenv("SERPER_API_KEY", "")
        if not key:
            results["serper"] = "NO KEY"
        else:
            try:
                r = await client.post(
                    "https://google.serper.dev/search",
                    json={"q": "test", "num": 1},
                    headers={"X-API-KEY": key}
                )
                if r.status_code == 200:
                    results["serper"] = "✅ OK"
                else:
                    results["serper"] = f"❌ {r.status_code}: {r.text[:80]}"
            except Exception as e:
                results["serper"] = f"❌ {str(e)[:60]}"
        
        # 3. EXA
        print("[3] EXA...")
        key = os.getenv("exa_ai_key", "") or os.getenv("EXA_API_KEY", "")
        if not key:
            results["exa"] = "NO KEY"
        else:
            try:
                r = await client.post(
                    "https://api.exa.ai/search",
                    json={"query": "test", "numResults": 1, "useAutoprompt": True},
                    headers={"x-api-key": key}
                )
                if r.status_code == 200:
                    results["exa"] = "✅ OK"
                else:
                    results["exa"] = f"❌ {r.status_code}: {r.text[:80]}"
            except Exception as e:
                results["exa"] = f"❌ {str(e)[:60]}"
        
        # 4. NEWSAPI
        print("[4] NEWSAPI...")
        key = os.getenv("NEWSAPI_KEY", "")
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
                    results["newsapi"] = "❌ 426 - EXHAUSTED (free tier limit)"
                else:
                    results["newsapi"] = f"❌ {r.status_code}: {r.text[:80]}"
            except Exception as e:
                results["newsapi"] = f"❌ {str(e)[:60]}"
        
        # 5. JINA
        print("[5] JINA...")
        key = os.getenv("jina_ai_key", "") or os.getenv("JINA_API_KEY", "")
        if not key:
            results["jina"] = "NO KEY"
        else:
            try:
                r = await client.get(
                    "https://s.jina.ai/test",
                    headers={"Authorization": f"Bearer {key}", "Accept": "application/json"}
                )
                if r.status_code == 200:
                    results["jina"] = "✅ OK"
                else:
                    results["jina"] = f"❌ {r.status_code}: {r.text[:80]}"
            except Exception as e:
                results["jina"] = f"❌ {str(e)[:60]}"
        
        # 6. YOU.COM
        print("[6] YOU.COM...")
        key = os.getenv("you_com_API", "") or os.getenv("YOU_COM_API_KEY", "")
        if not key:
            results["you.com"] = "NO KEY"
        else:
            try:
                r = await client.get(
                    f"https://api.ydc-index.io/search?query=test",
                    headers={"X-API-Key": key}
                )
                if r.status_code == 200:
                    results["you.com"] = "✅ OK"
                else:
                    results["you.com"] = f"❌ {r.status_code}: {r.text[:80]}"
            except Exception as e:
                results["you.com"] = f"❌ {str(e)[:60]}"
        
        # 7. GUARDIAN
        print("[7] GUARDIAN...")
        key = os.getenv("The_Guardian_API_key", "")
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
                    results["guardian"] = f"❌ {r.status_code}: {r.text[:80]}"
            except Exception as e:
                results["guardian"] = f"❌ {str(e)[:60]}"
        
        # 8. NEWSDATA
        print("[8] NEWSDATA...")
        key = os.getenv("NEWSDATA_API_KEY", "")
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
                    results["newsdata"] = f"❌ {r.status_code}: {r.text[:80]}"
            except Exception as e:
                results["newsdata"] = f"❌ {str(e)[:60]}"
        
        # 9. GITHUB
        print("[9] GITHUB...")
        token = os.getenv("GITHUB_TOKEN", "")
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
                    results["github"] = f"❌ {r.status_code}"
            except Exception as e:
                results["github"] = f"❌ {str(e)[:60]}"
    
    # Summary
    print("\n" + "="*60)
    print("RESEARCH API STATUS")
    print("="*60)
    
    alive, dead, no_keys = [], [], []
    
    for api, status in results.items():
        icon = "✅" if "✅" in status else ("⚠️" if "NO KEY" in status else "❌")
        print(f"{icon} {api:12} → {status}")
        if "✅" in status:
            alive.append(api)
        elif "NO KEY" in status:
            no_keys.append(api)
        else:
            dead.append(api)
    
    print("\n" + "-"*60)
    print(f"✅ ALIVE:   {', '.join(alive) if alive else 'NONE'}")
    print(f"❌ DEAD:    {', '.join(dead) if dead else 'NONE'}")
    print(f"⚠️  NO KEYS: {', '.join(no_keys) if no_keys else 'NONE'}")
    print("-"*60)

if __name__ == "__main__":
    asyncio.run(test_apis())
