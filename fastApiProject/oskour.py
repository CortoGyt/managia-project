import asyncio
import json
import httpx
from bson import ObjectId
from app.connector.eden_client import EdenAIClient
from app.connector.connectorBDD import MongoAccess

async def rescue_pending_videos():
    print("🚀 Démarrage du mode 'Bulldozer' (Sauvetage de crédits)...")
    
    eden_client = EdenAIClient()
    try:
        db = MongoAccess().video_collection
        print("✅ Connexion MongoDB établie.")
    except Exception as e:
        print(f"❌ Erreur MongoDB : {e}")
        return

    # 1. On cible les vidéos qui ont coûté de l'argent mais n'ont pas d'URL
    pending_videos = list(db.find({"video_url": "PENDING"}))
    
    if not pending_videos:
        print("✅ Aucune vidéo bloquée en 'PENDING' trouvée.")
        return

    print(f"🔍 {len(pending_videos)} vidéo(s) à sauver.")

    async with httpx.AsyncClient(timeout=30) as client:
        for video in pending_videos:
            db_id = video["_id"]
            public_id = video.get("public_id")
            
            print(f"\n--- 🛠️ Scan profond du job : {public_id} ---")
            
            try:
                # Appel à l'API de récupération (Gratuit car déjà payé)
                url_api = f"https://api.edenai.run/v2/video/generation_async/{public_id}"
                res = await client.get(url_api, headers=eden_client._headers)
                
                if res.status_code != 200:
                    print(f"❌ Erreur API EdenAI ({res.status_code})")
                    continue
                
                data = res.json()
                status = data.get("status")
                print(f"📡 Statut actuel : {status}")

                if status == "finished":
                    results = data.get("results", {})
                    video_url = None
                    
                    # --- STRATÉGIE DE SAUVETAGE ---
                    # On parcourt TOUTES les clés du dictionnaire results
                    # (Amazon Nova Reel se cache souvent sous 'amazon/nova-reel-v1:0')
                    for key, provider_content in results.items():
                        if isinstance(provider_content, dict):
                            # On teste tous les champs possibles
                            video_url = (
                                provider_content.get("video_resource_url") or 
                                provider_content.get("standardized_response", {}).get("video_resource_url")
                            )
                            
                            # Si c'est caché dans une liste 'items'
                            if not video_url and "items" in provider_content:
                                items = provider_content.get("items", [])
                                if items and isinstance(items[0], dict):
                                    video_url = items[0].get("video_resource_url")

                            if video_url:
                                print(f"✅ URL détectée sous la clé : '{key}'")
                                break

                    # On récupère le coût à la racine du JSON
                    final_cost = data.get("cost") or 0.0

                    if video_url:
                        # MISE À JOUR FINALE DE LA BASE
                        db.update_one(
                            {"_id": db_id},
                            {"$set": {
                                "video_url": video_url,
                                "cost": final_cost,
                                "status_rescue": "FIXED_BY_BULLDOZER"
                            }}
                        )
                        print(f"✨ RÉUSSITE ! Vidéo sauvée : {video_url}")
                    else:
                        print("⚠️ Job fini mais URL introuvable. Voici le JSON complet pour inspection :")
                        print(json.dumps(data, indent=2))
                
                elif status == "failed":
                    db.update_one({"_id": db_id}, {"$set": {"video_url": "FAILED"}})
                    print("💀 Le job a échoué (Failed) côté Eden AI.")
                else:
                    print(f"⏳ Le job est toujours en cours (Status: {status}). Réessaie dans 2 min.")

            except Exception as e:
                print(f"💥 Erreur lors de l'analyse : {e}")

    print("\n✅ Mission terminée. Vérifie ta base de données !")

if __name__ == "__main__":
    asyncio.run(rescue_pending_videos())