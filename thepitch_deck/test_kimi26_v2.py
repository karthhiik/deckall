"""Test Kimi-K2.6 with a proper system+user message."""
from openai import OpenAI

endpoint = "https://info-m98rto5s-eastus2.services.ai.azure.com/openai/v1"

client = OpenAI(
    base_url=endpoint,
    api_key="REDACTED_AZURE_KEY",
)

# Try with system message like the designer uses
completion = client.chat.completions.create(
    model="Kimi-K2.6",
    messages=[
        {"role": "system", "content": "You are a helpful assistant. Always respond with at least one sentence."},
        {"role": "user", "content": "Write a single HTML div with inline styles that says 'Hello World' in white text on a dark background. Return ONLY the HTML, nothing else."}
    ],
    max_tokens=500,
    temperature=0.7,
)
print(f"Model: {completion.model}")
content = completion.choices[0].message.content
print(f"Response length: {len(content or '')}")
print(f"Response: {content[:500] if content else 'EMPTY'}")
