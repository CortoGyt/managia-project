import requests
import os
from dotenv import load_dotenv

load_dotenv()
print(os.getenv('EDEN_API_KEY'))

response = requests.get(
    "https://api.edenai.run/v3/info",
    headers={
        "Authorization": f"Bearer {os.getenv('EDEN_API_KEY')}"
    }
)

print(response.json())
