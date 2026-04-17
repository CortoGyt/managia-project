from datetime import timedelta
from bson import ObjectId
from fastapi import APIRouter, HTTPException, UploadFile, File, Security

from app.api.dependencies import get_current_user, check_user_role
from app.crud.data_crud import (DataCleaningCRUD)
from app.models.data_model import DataCleaningResponse

router = APIRouter()

# Instanciation de l'objet CRUD pour les opérations de nettoyage de données
data_cleaning_crud = DataCleaningCRUD()


@router.post("/data-cleaning", response_model=dict)
async def data_cleaning(file: UploadFile, current_user=Security(get_current_user)):
    """
    Initialise une tâche de nettoyage de données à partir d'un fichier téléchargé.

    Cette route réserve un identifiant de tâche, télécharge le contenu du fichier 
    vers MongoDB et prépare le processus de traitement. L'accès est restreint 
    aux rôles "SuperAdmin" et "DataCleaner".

    Args:
        file (UploadFile): Le fichier source à nettoyer.
        current_user (User): L'utilisateur authentifié (injecté par Security).

    Raises:
        HTTPException: Si l'utilisateur n'a pas les permissions requises.
        HTTPException: Si le format du fichier est invalide (ValueError).
        HTTPException: En cas d'erreur lors de l'upload ou de l'initialisation en base.

    Returns:
        dict: Un dictionnaire contenant l'identifiant unique de la tâche (_id).
    """
    check_user_role(current_user, ["SuperAdmin", "DataCleaner"])

    try:
        # Créer la tâche et récupérer son _id
        task_id = data_cleaning_crud.create_data_cleaning_task()
        # Charger les données et associer au même _id
        response = data_cleaning_crud.upload_data_to_mongo(task_id, file)
        # Retourner l'identifiant de la tâche pour le suivi
        return {"_id": task_id}  # Retourne _id comme identifiant unique
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        # TODO: replace str(e) with generic message before prod
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/data-cleaning/{task_id}/status", response_model=DataCleaningResponse)
async def get_data_cleaning_status(task_id: str, current_user=Security(get_current_user)):
    """
    Récupère l'état d'avancement et les résultats d'une tâche de nettoyage spécifique.

    Permet de vérifier si le traitement est en cours, terminé ou en échec, 
    et fournit le lien vers le fichier de sortie si disponible. Accessible par 
    les rôles "DataOperator", "SuperAdmin" et "Viewer".

    Args:
        task_id (str): L'identifiant unique MongoDB de la tâche.
        current_user (User): L'utilisateur authentifié (injecté par Security).

    Raises:
        HTTPException: Si l'utilisateur n'a pas les droits de consultation.
        HTTPException: Si l'identifiant fourni ne correspond à aucune tâche existante.

    Returns:
        DataCleaningResponse: Un objet contenant le statut actuel et le chemin du fichier généré.
    """
    check_user_role(current_user, ["DataOperator", "SuperAdmin", "Viewer"])

    # Recherche la tâche avec l’ID MongoDB
    task = data_cleaning_crud.db.find_one({"_id": ObjectId(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return DataCleaningResponse(
        message=f"Task is currently {task.get('status')}",
        output_file=task.get("output_file")
    )