# from openai import OpenAI
# from azure.identity import DefaultAzureCredential, get_bearer_token_provider

# endpoint = "https://info-m98rto5s-eastus2.services.ai.azure.com/openai/v1"
# deployment_name = "Kimi-K2.6"
# token_provider = API

# client = OpenAI(
#     base_url=endpoint,
#     api_key=token_provider
# )

# completion = client.chat.completions.create(
#     model=deployment_name,
#     messages=[
#         {
#             "role": "user",
#             "content": "give me code for creating a  title slide in html css and the slide should be advance.",
#         }
#     ],
# )

# print(completion.choices[0].message)

#==========================
from fastapi.openapi.models import APIKey
from openai import OpenAI
from azure.identity import DefaultAzureCredential, get_bearer_token_provider

endpoint = "https://info-m98rto5s-eastus2.services.ai.azure.com/openai/v1"
deployment_name = "Kimi-K2-Thinking"
token_provider = APIKey

client = OpenAI(
    base_url=endpoint,
    api_key=token_provider
)

completion = client.chat.completions.create(
    model=deployment_name,
    messages=[
        {
            "role": "user",
            "content": "What is the capital of France?",
        }
    ],
)

print(completion.choices[0].message)