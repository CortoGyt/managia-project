import os
import requests
from dotenv import load_dotenv

load_dotenv()

def test_endpoints():
    api_key = os.getenv('MAILGUN_SENDING_API_KEY')
    domain = "sandbox585635e8321e4484b0672a7235d45584.mailgun.org"
    
    # On teste les deux endpoints possibles
    endpoints = [
        f"https://api.mailgun.net/v3/{domain}/messages",    # US
        f"https://api.eu.mailgun.net/v3/{domain}/messages" # EU
    ]

    for url in endpoints:
        print(f"\n--- Test sur : {url} ---")
        response = requests.post(
            url,
            auth=("api", api_key),
            data={
                "from": f"Mailgun Sandbox <postmaster@{domain}>",
                "to": "corto.gayetun@gmail.com",
                "subject": "Test Final",
                "text": "Hello !"
            }
        )
        print(f"Status: {response.status_code}")
        print(f"Réponse: {response.text}")

if __name__ == "__main__":
    test_endpoints()