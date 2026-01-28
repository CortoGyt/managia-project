import requests
import os
from dotenv import load_dotenv

load_dotenv()
# print(os.getenv('EDEN_API_KEY'))

response = requests.get(
    "https://api.edenai.run/v2/info/models?feature=video&subfeature=text_to_video",
    headers={
        "Authorization": f"Api-Key {os.getenv('EDEN_API_KEY')}"
    }
)

print(response.json())
