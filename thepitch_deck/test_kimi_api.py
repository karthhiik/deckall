import requests, json

r = requests.post(
    "https://openrouter.ai/api/v1/chat/completions",
    headers={
        "Authorization": "Bearer REDACTED_TOKEN",
        "Content-Type": "application/json",
    },
    json={
        "model": "moonshotai/kimi-k2",
        "messages": [{"role": "user", "content": "Say hello in 5 words"}],
        "max_tokens": 50,
    },
    timeout=30,
)
print(f"Status: {r.status_code}")
data = r.json()
if r.status_code == 200:
    content = data["choices"][0]["message"]["content"]
    print(f"Model: {data.get('model', 'unknown')}")
    print(f"Response: {content}")
else:
    print(f"Error: {json.dumps(data, indent=2)}")
