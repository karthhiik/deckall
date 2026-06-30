import requests, json

r = requests.post(
    "https://api.puter.com/puterai/openai/v1/chat/completions",
    headers={
        "Authorization": "Bearer REDACTED_TOKEN",
        "Content-Type": "application/json",
    },
    json={
        "model": "claude-sonnet-4-6",
        "max_tokens": 100,
        "messages": [{"role": "user", "content": "Say hello in 5 words"}],
    },
    timeout=30,
)
print(f"Status: {r.status_code}")
data = r.json()
if r.status_code == 200:
    print(f"Model: {data.get('model')}")
    content = data["choices"][0]["message"]["content"]
    print(f"Response: {content}")
else:
    print(f"Error: {json.dumps(data, indent=2)}")
