#!/usr/bin/env python3
"""
Test script pour vérifier que les nouveaux champs organization_id et group_id 
sont correctement capturés dans les sessions.
"""
import requests
import json
from datetime import datetime, timedelta

# Configuration
API_BASE_URL = "http://localhost:8002"
LOGIN_URL = f"{API_BASE_URL}/auth/login"
CREATE_SESSION_URL = f"{API_BASE_URL}/sessions/create_session"
GET_ALL_SESSIONS_URL = f"{API_BASE_URL}/sessions/all_session/"

# Identifiants d'un utilisateur formateur existant
TEST_EMAIL = "formateur@example.com"
TEST_PASSWORD = "formateur123"

def login(email: str, password: str) -> dict:
    """Se connecter et obtenir le token d'accès"""
    response = requests.post(
        LOGIN_URL,
        data={"username": email, "password": password}
    )
    if response.status_code == 200:
        return response.json()
    else:
        print(f"❌ Erreur de connexion: {response.status_code}")
        print(response.text)
        return None

def create_test_session(access_token: str) -> dict:
    """Créer une session de test"""
    headers = {"Authorization": f"Bearer {access_token}"}
    
    # Préparer les données de la session
    start_time = (datetime.now() + timedelta(days=1)).isoformat()
    
    session_data = {
        "session_name": "Test Session with Org Fields",
        "description": "Test pour vérifier que org_id et group_id sont capturés",
        "formateur_name": "Test Formateur",
        "start_time": start_time,
    }
    
    response = requests.post(
        CREATE_SESSION_URL,
        headers=headers,
        data=session_data,
    )
    
    if response.status_code == 201:
        return response.json()
    else:
        print(f"❌ Erreur lors de la création: {response.status_code}")
        print(response.text)
        return None

def get_all_sessions(access_token: str) -> list:
    """Récupérer toutes les sessions"""
    headers = {"Authorization": f"Bearer {access_token}"}
    
    response = requests.get(
        GET_ALL_SESSIONS_URL,
        headers=headers,
    )
    
    if response.status_code == 200:
        return response.json()
    else:
        print(f"❌ Erreur lors de la récupération: {response.status_code}")
        print(response.text)
        return None

def main():
    print("=" * 60)
    print("Test: Vérification des champs organization_id et group_id")
    print("=" * 60)
    
    # 1. Se connecter
    print(f"\n1️⃣ Connexion comme {TEST_EMAIL}...")
    auth_response = login(TEST_EMAIL, TEST_PASSWORD)
    if not auth_response:
        print("❌ Impossible de se connecter")
        return
    
    access_token = auth_response.get("access_token")
    user = auth_response.get("user")
    print(f"✅ Connecté avec succès!")
    print(f"   - Email: {user.get('email')}")
    print(f"   - Rôles: {user.get('roles')}")
    print(f"   - Organization ID: {user.get('organism_id')}")
    print(f"   - Group ID: {user.get('group_id')}")
    
    # 2. Créer une session
    print(f"\n2️⃣ Création d'une session de test...")
    new_session = create_test_session(access_token)
    if not new_session:
        print("❌ Impossible de créer la session")
        return
    
    print(f"✅ Session créée avec succès!")
    print(f"   - Session ID: {new_session.get('id')}")
    print(f"   - Session Name: {new_session.get('session_name')}")
    print(f"   - Organization ID: {new_session.get('organization_id')}")
    print(f"   - Group ID: {new_session.get('group_id')}")
    
    # 3. Vérifier que les champs sont présents et corrects
    print(f"\n3️⃣ Vérification des champs...")
    if new_session.get('organization_id'):
        print(f"✅ organization_id est présent: {new_session.get('organization_id')}")
    else:
        print(f"⚠️  organization_id est absent ou None")
    
    if new_session.get('group_id'):
        print(f"✅ group_id est présent: {new_session.get('group_id')}")
    else:
        print(f"⚠️  group_id est absent ou None")
    
    # 4. Récupérer toutes les sessions et afficher la dernière
    print(f"\n4️⃣ Récupération de toutes les sessions...")
    all_sessions = get_all_sessions(access_token)
    if not all_sessions:
        print("❌ Impossible de récupérer les sessions")
        return
    
    print(f"✅ {len(all_sessions)} session(s) trouvée(s)")
    
    # Afficher la dernière session
    if all_sessions:
        last_session = all_sessions[-1]
        print(f"\n📋 Dernière session créée:")
        print(f"   - Session Name: {last_session.get('session_name')}")
        print(f"   - Organization ID: {last_session.get('organization_id')}")
        print(f"   - Group ID: {last_session.get('group_id')}")
        print(f"   - Formateur: {last_session.get('formateur_name')}")
    
    # 5. Affichage du JSON complet pour vérification
    print(f"\n5️⃣ JSON complet de la dernière session créée:")
    print(json.dumps(last_session, indent=2, default=str))
    
    print("\n" + "=" * 60)
    print("✅ Test terminé!")
    print("=" * 60)

if __name__ == "__main__":
    main()
