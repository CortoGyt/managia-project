import os
import asyncio
import httpx
from typing import Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

# --- FONCTIONS UTILITAIRES (Accessibles partout) ---

def find_media_url(d):
    """Bulldozer : Cherche récursivement toute URL de média (image_resource_url ou video_resource_url)."""
    if isinstance(d, dict):
        # On check les clés standards de média chez Eden AI
        keys = ["video_resource_url", "image_resource_url", "resource_url", "image", "video"]
        for k in keys:
            if d.get(k) and isinstance(d[k], str) and d[k].startswith("http"):
                return d[k]
        # On creuse
        for v in d.values():
            res = find_media_url(v)
            if res: return res
    elif isinstance(d, list):
        for item in d:
            res = find_media_url(item)
            if res: return res
    return None

def find_cost(d):
    """Cherche récursivement n'importe quelle valeur numérique liée à un coût."""
    if isinstance(d, dict):
        for k, v in d.items():
            if "cost" in k.lower() and isinstance(v, (int, float)) and v > 0:
                return v
        for v in d.values():
            res = find_cost(v)
            if res: return res
    elif isinstance(d, list):
        for item in d:
            res = find_cost(item)
            if res: return res
    return None

# --- CLIENT PRINCIPAL ---

class EdenAIClient:
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("EDEN_API_KEY")
        if not self.api_key:
            raise ValueError("EdenAI API key is required.")

    @property
    def _headers(self):
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    async def call_factory_model(self, ai_model_instance, prompt: str) -> Dict[str, Any]:
        payload = ai_model_instance.build_payload(prompt)
        url = ai_model_instance.endpoint
        
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(url, headers=self._headers, json=payload)
            if response.status_code >= 400:
                raise Exception(f"EdenAI API Error ({response.status_code}): {response.text}")
            
            data = response.json()
            class_name = ai_model_instance.__class__.__name__.lower()
            extracted_cost = float(find_cost(data) or 0.0)

            if "text" in class_name:
                provider = ai_model_instance.provider
                result = data.get(provider, {})
                return {"generated_text": result.get("generated_text", ""), "cost": extracted_cost}

            elif "image" in class_name:
                image_url = find_media_url(data)
                if not image_url:
                    raise Exception(f"EdenAI n'a renvoyé aucune image. Réponse: {str(data)[:200]}")
                return {"image_url": image_url, "cost": extracted_cost}
                
            elif "video" in class_name:
                return {"public_id": data.get("public_id"), "cost": extracted_cost}

            return data

    async def wait_for_video(self, public_id: str, provider: str) -> str:
        """Polling asynchrone sécurisé avec bulldozer."""
        url = f"https://api.edenai.run/v2/video/generation_async/{public_id}"
        
        async with httpx.AsyncClient(timeout=None) as client:
            for i in range(120): # Augmenté à 30min pour Nova Reel
                # --- FIX : On dort AU DÉBUT pour garantir l'intervalle même en cas d'erreur ---
                await asyncio.sleep(20) 
                
                try:
                    res = await client.get(url, headers=self._headers)
                    status_data = res.json()
                    status = status_data.get("status")
                    
                    print(f"Tentative {i+1}: Status={status} (ID: {public_id})")
                    
                    if status == "finished":
                        # Utilisation du bulldozer sur TOUT le JSON
                        video_url = find_media_url(status_data)
                        if video_url: 
                            print(f"Succès ! URL trouvée : {video_url}")
                            return video_url
                        
                        # Si status fini mais pas d'URL (latence S3), on ne raise pas d'erreur, on continue juste
                        print("Status 'finished' mais l'URL n'est pas encore là. Prochain tour...")
                    
                    elif status == "failed":
                        raise Exception(f"Génération vidéo échouée: {status_data}")
                        
                except Exception as e:
                    if "failed" in str(e).lower(): raise e
                    print(f"Erreur pendant le polling (tour {i+1}): {e}")
                    # Ici, le "continue" est implicite, et on attendra bien les 20s du prochain tour.

            raise Exception(f"Timeout : Vidéo non prête après 30min. ID: {public_id}")