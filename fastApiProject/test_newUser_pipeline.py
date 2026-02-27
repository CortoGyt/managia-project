import os
from datetime import timedelta
from app.auth.oauth2 import create_session_token  # Ta fonction pour créer le token
from app.connector.connectorBDD import MongoAccess
from app.core.config import settings

def simulate_import_and_generate_link(email: str):
    # Simulation
    db = MongoAccess().users_collection
    
    test_user = {
        "email": email,
        "nom": "Testeur",
        "hashed_password": "PENDING",
        "is_active": True,
        "is_configured": False,
          "roles": [
            "Formé"
        ],
        "organism":"test",
    }
    
    # On nettoie si l'utilisateur existe déjà
    db.delete_one({"email": email})
    db.insert_one(test_user)
    print(f" Utilisateur {email} créé avec 'PENDING' et 'is_configured: False'")

    # Génération du Token
    token = create_session_token(
        email=email, 
        session_name="registration", 
        expires_delta=timedelta(hours=24)
    )

    # URL de test
    base_url = "http://localhost:3000/sign-up"
    # Change 'token=' par 'session_token='
    finalize_url = f"{base_url}?session_token={token}"
    
    print("\n--- SIMULATION MAIL ---")
    print(f"Destinataire : {email}")
    print(f"Sujet : Bienvenue ! Configurez votre compte")
    print(f"Lien à cliquer : {finalize_url}")
    print("------------------------\n")

if __name__ == "__main__":
    simulate_import_and_generate_link("test@example.com")