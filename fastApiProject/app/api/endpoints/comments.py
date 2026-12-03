from datetime import datetime, timezone

from app.api.dependencies import exiger_roles
from app.core.audit import AuditAction, cible_avec_nom, tracer_audit
from app.core.logger import get_logger
from app.crud.comments_crud import CommentaireCRUD
from app.models.comments_model import CommentModel, CommentModelDisplay
from fastapi import APIRouter, Form, HTTPException, Security

router = APIRouter()
crud = CommentaireCRUD()
logger = get_logger(__name__)

@router.post("/", response_model=CommentModelDisplay, status_code=201)
async def creer_commentaire(
        titre: str = Form(...),
        rating: int = Form(...),
        contenu: str = Form(...),
        current_user=Security(exiger_roles("Admin", "Formateur", "Formé"))):

    # 1. Déclenche manuellement la validation Pydantic pour les données du formulaire
    # C'est ce qui lèvera l'erreur 422 pour une note à 0 ou 6
    try:
        commentaire_data = CommentModel(
            user_email=current_user.email,
            organism_id=current_user.organism_id,
            titre=titre,
            rating=rating,
            contenu=contenu,
            created_at=datetime.now(timezone.utc),
        )
    except ValueError:
        # Convertit les erreurs de validation Pydantic en erreurs FastAPI 422
        raise HTTPException(status_code=422, detail="Données de commentaire invalides")

    # 2. Transmet le modèle validé au CRUD
    return crud.ajouter_commentaire(commentaire_data)


@router.get("/", response_model=list[CommentModelDisplay])
async def lire_commentaires(current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur", "Formé"))):
    """
    Renvoie la liste des CommentModelDisplay filtrée selon le rôle de l'utilisateur :
    - SuperAdmin : tous les commentaires
    - Admin/Formateur : commentaires de leur organisme
    - Formé : uniquement ses propres commentaires
    """
    return crud.obtenir_tous_les_commentaires(current_user)


@router.get("/{comments_id}", response_model=CommentModelDisplay)
async def lire_commentaire(comments_id: str, current_user=Security(exiger_roles("SuperAdmin"))):
    return crud.obtenir_commentaire_par_id(comments_id)


@router.delete("/{comments_id}", response_model=CommentModelDisplay)
async def supprimer_commentaire_endpoint(comments_id: str, current_user=Security(exiger_roles("SuperAdmin"))):
    try:
        commentaire = crud.supprimer_commentaire(comments_id)
    except Exception as e:
        tracer_audit(logger, AuditAction.COMMENT_DELETE, current_user.email, comments_id, erreur=e)
        raise
    tracer_audit(
        logger,
        AuditAction.COMMENT_DELETE,
        current_user.email,
        cible_avec_nom(commentaire.titre, comments_id),
        commentaire.organism_id,
    )
    return commentaire
