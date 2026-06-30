"""Test Kimi-K2.6 on Azure with the correct auth method."""
from openai import OpenAI

endpoint = "https://info-m98rto5s-eastus2.services.ai.azure.com/openai/v1"
deployment_name = "Kimi-K2.6"

# Azure AI endpoint with empty api_key (uses default auth)
client = OpenAI(
    base_url=endpoint,
    api_key="REDACTED_AZURE_KEY",
)

completion = client.chat.completions.create(
    model=deployment_name,
    messages=[
        {"role": "user", "content": "Say hello in 5 words"}
    ],
    max_tokens=50,
)
print(f"Model: {completion.model}")
print(f"Response: {completion.choices[0].message.content}")
