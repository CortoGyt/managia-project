import requests
import os

response = requests.get(
    "https://api.edenai.run/v3/info",
    headers={
        "Authorization": f"Bearer {os.getenv('EDEN_API_KEY')}"
    }
)

print(response.json())
