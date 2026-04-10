import io
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Security, Form, UploadFile, File
from pydantic.v1 import validate_email
from pydantic.v1.errors import EmailError
import pandas as pd
from bson import ObjectId

from app.api.dependencies import get_current_user, check_user_role
from app.models.session_model import SessionBase, SessionDisplay, SessionUpdate
from app.crud.sessions_crud import SessionCRUD
from app.connector.connectorBDD import MongoAccess


router = APIRouter()
session_crud = SessionCRUD()


@router.post("/create_session", response_model=SessionDisplay, status_code=201)
async def create_session(
        session_name: str = Form(...),
        description: str = Form(None),
        formateur_name: str = Form(...),
        start_time: str = Form(...),
        file: UploadFile = File(None),
        current_user=Security(get_current_user)
):
    """
    Crée une nouvelle session de formation avec importation optionnelle de participants.

    Cette route valide le format de la date de début, extrait les emails depuis un fichier 
    téléchargé (CSV, TXT ou Excel), et initialise une session d'une durée par défaut de 24h.

    Args:
        session_name (str): Le nom de la session.
        description (str, optional): Description détaillée des objectifs de la session.
        formateur_name (str): Nom du formateur responsable.
        start_time (str): Heure de début au format ISO (YYYY-MM-DDTHH:MM:SS).
        file (UploadFile, optional): Fichier contenant la liste des emails des participants.
        current_user (User): L'utilisateur authentifié (SuperAdmin ou Formateur).

    Raises:
        HTTPException: Si le format de la date est invalide (400).
        HTTPException: Si une adresse email extraite est malformée (400).
        HTTPException: Si l'utilisateur n'a pas les droits requis.

    Returns:
        SessionDisplay: Les détails de la session créée et stockée en base.
    """
    check_user_role(current_user, ["SuperAdmin", "Admin", "Formateur"])
    
    try:
        start_time_dt = datetime.fromisoformat(start_time)
    except ValueError:
        raise HTTPException(
            status_code=400, detail="Invalid datetime format. Use ISO format (YYYY-MM-DDTHH:MM:SS)")

    emails_list = []
    if file:
        content = await file.read()
        file_type = file.filename.split('.')[-1]
        if file_type in ['csv', 'txt']:
            emails_list = content.decode('utf-8-sig').splitlines()
        elif file_type in ['xls', 'xlsx']:
            df = pd.read_excel(io.BytesIO(content))
            emails_list = df.iloc[:, 0].tolist()

    valid_emails = []
    for email in emails_list:
        # Nettoyage pour éviter les espaces ou les valeurs NaN d'Excel
        email = email.strip() if isinstance(email, str) else str(email).strip()
        
        if not email or email.lower() == 'nan':
            continue

        try:
            # validate_email de pydantic.v1 renvoie un tuple (name, email)
            name, valid_addr = validate_email(email)
            valid_emails.append(valid_addr)
        except (EmailError, ValueError, AssertionError):
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid email format: {email}"
            )

    # Convertir les emails en participant IDs (ObjectIds depuis users_db)
    participant_ids = []
    if valid_emails:
        mongo = MongoAccess()
        users = mongo.db["users_db"].find({"email": {"$in": valid_emails}})
        participant_ids = [str(user["_id"]) for user in users]

    session_data = SessionBase(
        session_name=session_name,
        description=description,
        formateur_name=formateur_name,
        formateur_id=str(current_user.id),
        start_time=start_time_dt,
        end_time=start_time_dt + timedelta(hours=24),
        participants=participant_ids if participant_ids else None,
        emails=valid_emails if valid_emails else None,
        organization_id=current_user.organism_id,
        group_id=current_user.group_id
    )
    
    new_session = session_crud.create_session(session_data)
    return SessionDisplay(**new_session)


@router.get("/all_session/", response_model=list[SessionDisplay])
async def read_all_session(current_user=Security(get_current_user)):
    """
    Récupère la liste complète de toutes les sessions de formation.

    Args:
        current_user (User): L'utilisateur authentifié (SuperAdmin ou Formateur).

    Returns:
        list[SessionDisplay]: Une liste d'objets représentant l'ensemble des sessions.
    """
    check_user_role(current_user, ["SuperAdmin", "Admin", "Formateur"])
    sessions = session_crud.get_all_sessions(
        roles=current_user.roles,
        formateur_id=str(current_user.id)
    )
    return [SessionDisplay(**session) for session in sessions]


@router.get("/get/{session_id}", response_model=SessionDisplay)
async def get_session(session_id: str, current_user=Security(get_current_user)):
    """
    Récupère les détails d'une session spécifique par son identifiant.

    Args:
        session_id (str): L'identifiant unique (ObjectId) de la session.
        current_user (User): L'utilisateur authentifié.

    Raises:
        HTTPException: Si la session est introuvable.

    Returns:
        SessionDisplay: Les données de la session correspondante.
    """
    check_user_role(current_user, ["SuperAdmin", "Admin", "Formateur", "Formé"])
    session = session_crud.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.delete("/delete/{session_id}")
async def delete_session(session_id: str, current_user=Security(get_current_user)):
    """
    Supprime une session de formation de la base de données.

    Args:
        session_id (str): L'identifiant unique de la session à supprimer.
        current_user (User): L'utilisateur authentifié (SuperAdmin ou Formateur).

    Returns:
        dict: Un message de confirmation de la suppression.
    """
    check_user_role(current_user, ["SuperAdmin", "Admin", "Formateur"])
    delete = session_crud.delete_session(session_id)
    return delete


@router.put("/update/{session_id}", response_model=SessionDisplay)
async def update_session(session_id: str, session_update_data: SessionUpdate, current_user=Security(get_current_user)):
    """
    Met à jour les informations d'une session existante.

    Args:
        session_id (str): L'identifiant unique de la session.
        session_update_data (SessionUpdate): Les nouvelles données pour la mise à jour.
        current_user (User): L'utilisateur authentifié (SuperAdmin ou Formateur).

    Raises:
        HTTPException: Si la session n'est pas trouvée (404).

    Returns:
        SessionDisplay: Les données de la session après modification.
    """
    check_user_role(current_user, ["SuperAdmin", "Admin", "Formateur"])
    updated_session = session_crud.update_session(
        session_id, session_update_data)
    if updated_session:
        return updated_session
    raise HTTPException(status_code=404, detail="Session not found")