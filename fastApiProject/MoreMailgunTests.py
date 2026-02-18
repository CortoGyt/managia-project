import os
import requests
from dotenv import load_dotenv

# 1. On charge le .env pour récupérer ta vraie clé
load_dotenv()

def send_simple_message_templates():
    # 2. Récupération de la clé (on utilise le nom exact de ton .env)
    api_key = os.getenv('MAILGUN_SENDING_API_KEY')
    domain = "sandbox585635e8321e4484b0672a7235d45584.mailgun.org"
    
    return requests.post(
        f"https://api.mailgun.net/v3/{domain}/messages",
        auth=("api", api_key),
        data={
            "from": f"Mailgun Sandbox <postmaster@{domain}>",
            "to": "Corto GAYET <corto.gayetun@gmail.com>",
            "subject": "Hello Corto GAYET",
            "template": "invitation template",
            # 3. On passe les variables attendues par ton template
            "h:X-Mailgun-Variables": '{"invite_link": "https://google.com", "session_name": "Test Session"}'
        })

# 4. On exécute et on affiche le résultat
if __name__ == "__main__":
    response = send_simple_message_templates()
    print(f"Status: {response.status_code}")
    print(f"Réponse: {response.text}")