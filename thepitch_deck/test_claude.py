import requests, json

r = requests.post(
    "https://api.anthropic.com/v1/messages",
    headers={
        "x-api-key": "REDACTED_ANTHROPIC_KEY",
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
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
    print(f"Response: {data['content'][0]['text']}")
else:
    print(f"Error: {json.dumps(data, indent=2)}")
