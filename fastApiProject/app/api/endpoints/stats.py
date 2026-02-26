from fastapi import APIRouter, Security
from app.api.dependencies import get_current_user
from app.connector.connectorBDD import MongoAccess

router = APIRouter()
db = MongoAccess()

@router.get("/global-usage")
async def get_global_usage(current_user=Security(get_current_user)):
    """
    Calcule et retourne les statistiques d'utilisation agrégées par modèle pour l'utilisateur.

    Cette route scanne les collections de texte, d'image et de vidéo pour extraire 
    les coûts financiers, la consommation de tokens et le volume de requêtes. 
    Elle s'adapte dynamiquement aux variations de schémas entre les collections 
    (ex: 'modelused' vs 'generation_model.name').

    Args:
        current_user (User): L'utilisateur authentifié dont on souhaite extraire l'usage.

    Raises:
        HTTPException: En cas d'échec de la connexion à MongoDB ou de l'exécution du pipeline.

    Returns:
        list[dict]: Une liste d'objets contenant pour chaque modèle : 
                    le type, le coût total arrondi, le nombre de tokens et le nombre de requêtes.
    """
    user_email = current_user.email
    
    # On définit les collections à scanner
    collections = [
        {"name": "text_collection", "type": "Texte"},
        {"name": "image_collection", "type": "Image"},
        {"name": "video_collection", "type": "Vidéo"}
    ]
    
    summary = []

    for col_info in collections:
        # Récupération dynamique de la collection via l'objet MongoAccess
        collection = getattr(db, col_info["name"])
        
        # 
        pipeline = [
            # 1. Filtrage par utilisateur
            {"$match": {"user_email": user_email}},
            
            # 2. Groupement par modèle et calcul des sommes
            {
                "$group": {
                    "_id": {
                        # Gestion de l'hétérogénéité des schémas de données
                        "$ifNull": ["$modelused", "$generation_model.name"]
                    },
                    "total_cost": {"$sum": "$cost"},
                    "total_tokens_in": {"$sum": "$tokens_in"},
                    "total_tokens_out": {"$sum": {"$ifNull": ["$tokens_out", 0]}},
                    "request_count": {"$sum": 1}
                }
            },
            
            # 3. Formatage final et nettoyage
            {
                "$project": {
                    "model": "$_id",
                    "type": {"$literal": col_info["type"]},
                    "total_cost": {"$round": ["$total_cost", 4]},
                    "total_tokens": {"$add": ["$total_tokens_in", "$total_tokens_out"]},
                    "request_count": 1,
                    "_id": 0
                }
            }
        ]
        
        # Exécution de l'agrégation
        results = await collection.aggregate(pipeline).to_list(length=100)
        summary.extend(results)

    return summary