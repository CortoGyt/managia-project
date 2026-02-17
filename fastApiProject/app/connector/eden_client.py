import os
import asyncio
import httpx
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv

load_dotenv()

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

    # --- MÉTHODES D'EXTRACTION ROBUSTES ---

    def _recursive_find_cost(self, data: Any) -> float:
        """Parcourt récursivement le JSON pour trouver la première valeur de 'cost' > 0."""
        if isinstance(data, dict):
            # Si on trouve la clé cost et qu'elle a une valeur
            if "cost" in data and data["cost"] is not None:
                try:
                    val = float(data["cost"])
                    if val > 0: return val
                except (ValueError, TypeError):
                    pass
            # Sinon on cherche dans les sous-objets
            for v in data.values():
                res = self._recursive_find_cost(v)
                if res > 0: return res
        elif isinstance(data, list):
            for item in data:
                res = self._recursive_find_cost(item)
                if res > 0: return res
        return 0.0

    def _extract_video_url(self, data: Dict, provider: str) -> Optional[str]:
        """Cherche récursivement n'importe quelle clé contenant une URL vidéo."""
        def find_vid(d):
            if isinstance(d, dict):
                # Clés classiques Eden AI pour la vidéo
                for k in ["video_resource_url", "video_url", "resource_url"]:
                    if d.get(k): return d[k]
                for v in d.values():
                    res = find_vid(v)
                    if res: return res
            elif isinstance(d, list):
                for i in d:
                    res = find_vid(i)
                    if res: return res
            return None

        return find_vid(data)

    # --- CŒUR DU CLIENT ---

    async def call_factory_model(self, ai_model_instance, prompt: str) -> Dict[str, Any]:
        payload = ai_model_instance.build_payload(prompt)
        url = ai_model_instance.endpoint
        provider = ai_model_instance.provider
        
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(url, headers=self._headers, json=payload)
            if response.status_code >= 400:
                raise Exception(f"EdenAI Error: {response.text}")
            
            data = response.json()
            class_name = ai_model_instance.__class__.__name__.lower()

            # Extraction du coût via la nouvelle méthode récursive
            extracted_cost = self._recursive_find_cost(data)

            # --- LOGIQUE IMAGE ---
            if "image" in class_name:
                def find_items(d):
                    if isinstance(d, dict):
                        if "items" in d: return d["items"]
                        for v in d.values():
                            res = find_items(v)
                            if res: return res
                    return []
                
                items = find_items(data)
                img_url = items[0].get("image_resource_url") if items else None
                return {"image_url": img_url, "cost": extracted_cost}

            # --- LOGIQUE TEXTE ---
            elif "text" in class_name:
                # On tente de trouver generated_text dans la réponse du provider
                result = data.get(provider, {})
                if not result: # fallback bulldozer pour le texte
                    for v in data.values():
                        if isinstance(v, dict) and "generated_text" in v:
                            result = v
                            break
                            
                return {
                    "generated_response": result.get("generated_text", ""), 
                    "cost": extracted_cost
                }

            # --- LOGIQUE VIDÉO (ASYNC) ---
            elif "video" in class_name:
                return {
                    "public_id": data.get("public_id"),
                    "cost": extracted_cost # Souvent 0 au début
                }

            return {**data, "cost": extracted_cost}

    async def wait_for_video(self, public_id: str, provider: str) -> tuple[Optional[str], float]:
        """Effectue le polling et récupère l'URL ainsi que le coût final."""
        url = f"https://api.edenai.run/v2/video/generation_async/{public_id}"
        
        async with httpx.AsyncClient(timeout=None) as client:
            for i in range(90): # Max 30 minutes (90 * 20s)
                await asyncio.sleep(20)
                res = await client.get(url, headers=self._headers)
                status_data = res.json() 
                
                status = status_data.get("status")
                print(f"[Polling] Tentative {i+1} - Status: {status}", flush=True)

                if status == "finished":
                    video_url = self._extract_video_url(status_data, provider)
                    
                    # Correction majeure : on cherche le coût final de manière récursive
                    final_cost = self._recursive_find_cost(status_data)
                    
                    if video_url == "FAILED_INTERNAL":
                        return None, final_cost
                    
                    if video_url:
                        print(f"✅ Vidéo terminée. Coût final : {final_cost}")
                        return video_url, final_cost
                    
                    print("-> Status fini mais URL non encore disponible (latence S3).", flush=True)
                
                elif status == "failed":
                    final_cost = self._recursive_find_cost(status_data)
                    return None, final_cost
                    
            return None, 0.0