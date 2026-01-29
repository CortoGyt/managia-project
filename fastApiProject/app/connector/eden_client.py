import os
from typing import List, Optional
from app.core.config import settings
import httpx
import asyncio
from dotenv import load_dotenv

load_dotenv()

EDEN_API_KEY = os.getenv("EDEN_API_KEY")


class EdenAIClient:
    """
    Client pour interagir avec l'API Eden AI.

    Gère la génération de texte, d'images et de vidéos.
    Les endpoints pour texte et v3/universal-ai sont statiques,
    mais le provider ou le modèle utilisé peut être choisi dynamiquement.
    """

    @property
    def _headers(self):
        # Utilisation du format qui a fonctionné dans ton script de test
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
            }     
    # URL statique pour génération images
    IMAGE_BASE_URL = "https://api.edenai.run/v3/universal-ai"

    # URL statique pour génération de texte
    TEXT_BASE_URL = "https://api.edenai.run/v2/text/generation"
    
    # URL statique pour génération de vidéos
    VIDEO_BASE_URL = "https://api.edenai.run/v2/video/generation_async"
    

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialise le client EdenAI.

        Args:
            api_key (str, optional): Clé API EdenAI. Si None, prendra EDEN_API_KEY env.
        """
        self.api_key = api_key or EDEN_API_KEY
        if not self.api_key:
            raise ValueError("EdenAI API key is required.")

    async def call_factory_model(self, ai_model_instance, prompt: str):
        """
        Méthode universelle qui utilise les payloads générés par la Factory.
        """
        # 1. On génère le payload spécifique (Image, Video ou Texte)
        payload = ai_model_instance.build_payload(prompt)
        
        # 2. On détermine l'URL (soit celle de la config, soit la constante)
        # On peut rajouter une logique simple pour l'URL si elle n'est pas dans config
        url = ai_model_instance.endpoint
        if not url:
            # Fallback simple selon le type d'instance
            class_name = ai_model_instance.__class__.__name__.lower()
            if "image" in class_name:
                url = "https://api.edenai.run/v3/universal-ai"
            elif "video" in class_name:
                url = "https://api.edenai.run/v2/video/generation_async"
            else:
                url = "https://api.edenai.run/v2/text/generation"

        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(url, headers=self._headers, json=payload)
            if response.status_code >= 400:
                raise Exception(f"EdenAI Factory Error: {response.text}")
            return response.json()
        
    async def call_text_generation(
        self,
        prompt: str,
        provider: str,
        selected_model: str,
        max_tokens: int = 500
    ) -> dict:

        payload = {
            "text": prompt,
            "max_tokens": max_tokens,
            "providers": [provider],
            "settings": {provider: selected_model}
        }

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                self.TEXT_BASE_URL,
                headers=self._headers,
                json=payload
            )
        if response.status_code != 200:
            raise Exception(f"Eden AI API error ({response.status_code}): {response.text}")

        data = response.json()
        
        if provider not in data:
            raise Exception(f"Provider '{provider}' not found in EdenAI response")

        result = data[provider]
        
        # Si le provider renvoie un statut "fail" au lieu de crash l'API
        if result.get("status") == "fail":
            error_msg = result.get("error", {}).get("message", "Unknown provider error")
            raise Exception(f"EdenAI Provider Error ({provider}): {error_msg}")
        
        return {
            "provider": provider,
            "model_used": selected_model,
            "generated_text": result.get("generated_text", ""),
            "cost": float(result.get("cost", 0)),
        }
        
    async def generate_image(
        self, 
        prompt: str, 
        model_path: str, 
        resolution: str = "1024x1024"
    ) -> dict:
        """
        Génère une image via l'endpoint Universal AI d'Eden AI (v3).
        """
        # Eden AI Universal attend le provider séparément ou inclus dans le model
        # Exemple attendu : provider="replicate", model="replicate/flux-1-schnell"
        provider = model_path.split('/')[0]

        universal_payload = {
            "providers": provider,          
            "model": model_path,        
            "input": {
                "text": prompt,     
                "resolution": resolution
                }
        }

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                self.IMAGE_BASE_URL, 
                headers=self._headers, 
                json=universal_payload
            )
            
        if response.status_code != 200:
            # On affiche le payload en cas d'erreur pour debugger dans les logs
            print(f"DEBUG PAYLOAD SENT: {universal_payload}")
            raise Exception(f"Eden AI Image Error ({response.status_code}): {response.text}")

        data = response.json()
        
        # On vérifie si le statut est bien success
        if data.get("status") != "success":
            raise Exception(f"EdenAI Error: {data.get('error') or 'Unknown error'}")

        output = data.get("output", {})
        items = output.get("items", [])
        
        if not items:
            raise Exception(f"Aucune image trouvée dans la réponse. Data: {data}")

        # On récupère soit l'URL, soit le contenu Base64 (champ 'image')
        # Ton ImageCRUD s'occupera de l'envoyer sur ImgBB
        image_content = items[0].get("image") or items[0].get("image_resource_url")

        return {
            "image_urls": [image_content], 
            "cost": float(data.get("cost", 0))
        }
    async def generate_video_start(self, prompt: str, provider: str, model_id: str) -> str:
        """ÉTAPE 1 : Lance la génération et récupère l'ID (Le moment où on paie)"""
        payload = {
            "providers": [provider],
            "text": prompt,
            "settings": {provider: model_id}
        }
        
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(self.VIDEO_BASE_URL, headers=self._headers, json=payload)
            data = response.json()
            
            # CORRECTION : Le public_id est à la racine de la réponse
            public_id = data.get("public_id")
            if not public_id:
                raise Exception(f"Erreur EdenAI (Job non créé) : {data}")
            
            print(f"--- JOB VIDÉO PAYÉ : {public_id} ---")
            return public_id

    async def wait_for_video(self, public_id: str, provider: str) -> str:
        """ÉTAPE 2 : Attend le résultat (Polling gratuit)"""
        async with httpx.AsyncClient(timeout=None) as client: # timeout=None est vital ici
            for i in range(80): # Max 20 minutes
                await asyncio.sleep(15)
                
                try:
                    res = await client.get(f"{self.VIDEO_BASE_URL}/{public_id}", headers=self._headers)
                    status_data = res.json()
                except Exception as e:
                    print(f"Erreur réseau (essai {i}), on continue...")
                    continue

                status = status_data.get("status")
                
                if status == "finished":
                    results = status_data.get("results", {})
                    
                    # On cherche dynamiquement la clé (ex: 'amazon' ou 'amazon/amazon.nova...')
                    provider_key = next((k for k in results.keys() if provider in k), None)
                    
                    if provider_key:
                        p_data = results[provider_key]
                        # On essaie de trouver l'URL là où elle se cache
                        video_url = p_data.get("video_resource_url") or \
                                    (p_data.get("generated_videos", [{}])[0].get("video_resource_url"))
                        
                        if video_url:
                            return video_url
                            
                    # Si on arrive ici, on log la structure pour comprendre
                    print(f"DEBUG: Structure reçue inattendue: {status_data}")
                    raise Exception("Lien vidéo non trouvé dans la réponse finale.")
                if status == "failed":
                    raise Exception(f"La génération a échoué côté Eden AI : {status_data}")

            raise Exception(f"Timeout : Vidéo non prête après 20min. ID de secours : {public_id}")