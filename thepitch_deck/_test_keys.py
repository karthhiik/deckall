"""Live-test the provided API keys. Reports working/dead per provider."""
import requests, sys

KEYS = {
    "jina": "jina_e1191f4533dd43159e1988f194f192d0elUYW3lMkR9WhG3pQ17IXH1Li5gV",
    "firecrawl": "fc-591299fcdcd7471aaa918efdda9bd2e0",
    "alpha_vantage": "EY17AW33VXDBLAP0",
    "finnhub": "d8ule9hr01qrt65sl2rgd8ule9hr01qrt65sl2s0",
    "fred": "371a72ab8d6a714185356f0dcc642de3",
}

def t(name, fn):
    try:
        ok, info = fn()
        print(f"{'OK ' if ok else 'DEAD'} {name:14} {info}")
    except Exception as e:
        print(f"ERR  {name:14} {str(e)[:120]}")

def jina():
    r = requests.get("https://r.jina.ai/https://example.com",
                     headers={"Authorization": "Bearer "+KEYS['jina']}, timeout=25)
    return r.status_code==200, f"HTTP {r.status_code}, {len(r.text)} chars"

def firecrawl():
    r = requests.post("https://api.firecrawl.dev/v1/scrape",
                      headers={"Authorization":"Bearer "+KEYS['firecrawl'],"Content-Type":"application/json"},
                      json={"url":"https://example.com","formats":["markdown"]}, timeout=40)
    return r.status_code==200, f"HTTP {r.status_code}, {r.text[:80]}"

def alpha():
    r = requests.get("https://www.alphavantage.co/query",
                     params={"function":"GLOBAL_QUOTE","symbol":"IBM","apikey":KEYS['alpha_vantage']}, timeout=25)
    j = r.json()
    has = "Global Quote" in j and j["Global Quote"]
    return bool(has), f"HTTP {r.status_code}, keys={list(j.keys())[:3]}"

def finnhub():
    r = requests.get("https://finnhub.io/api/v1/quote",
                     params={"symbol":"AAPL","token":KEYS['finnhub']}, timeout=25)
    j = r.json()
    return r.status_code==200 and j.get("c",0)>0, f"HTTP {r.status_code}, price={j.get('c')}"

def fred():
    r = requests.get("https://api.stlouisfed.org/fred/series/observations",
                     params={"series_id":"GDP","api_key":KEYS['fred'],"file_type":"json","limit":1}, timeout=25)
    j = r.json()
    return r.status_code==200 and "observations" in j, f"HTTP {r.status_code}, obs={len(j.get('observations',[]))}"

t("jina", jina)
t("firecrawl", firecrawl)
t("alpha_vantage", alpha)
t("finnhub", finnhub)
t("fred", fred)
