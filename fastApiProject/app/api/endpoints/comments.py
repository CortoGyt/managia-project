import uuid
from typing import List
from fastapi import APIRouter, Security, Form, HTTPException

from app.api.dependencies import get_current_user, require_roles
from app.models.comments_model import CommentModelDisplay, CommentModel
from app.crud.comments_crud import CommentaireCRUD

router = APIRouter()
crud = CommentaireCRUD()

@router.post("/comments/create_comments", response_model=CommentModelDisplay, status_code=201)
async def create_commentaire(
        titre: str = Form(...),
        rating: int = Form(...),
        contenu: str = Form(...),
        current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))):
    
    # 1. Manually trigger Pydantic validation for Form data
    # This is what will throw the 422 error for rating 0 or 6
    try:
        commentaire_data = CommentModel(
            user_email=current_user.email,
            titre=titre,
            rating=rating,
            contenu=contenu
        )
    except ValueError as e:
        # This converts Pydantic validation errors into FastAPI 422 errors
        raise HTTPException(status_code=422, detail="Invalid comment data")

    # 2. Pass the validated model to CRUD
    return crud.add_comment(commentaire_data)


@router.get("/comments/read_all", response_model=List[CommentModelDisplay])
async def read_commentaires(current_user=Security(require_roles("SuperAdmin"))):
    """
    Returns CommentModelDisplay list to ensure ObjectIds are converted to strings.
    """
    return crud.get_all_comments()


@router.get("/comments/{comments_id}", response_model=CommentModelDisplay)
async def read_commentaire(comments_id: str, current_user=Security(require_roles("SuperAdmin"))):
    return crud.get_comment_by_id(comments_id)


@router.delete("/comments/{comments_id}", response_model=CommentModelDisplay)
async def delete_commentaire(comments_id: str, current_user=Security(require_roles("SuperAdmin"))):
    return crud.delete_comment(comments_id)