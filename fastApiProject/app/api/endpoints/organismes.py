from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from app.crud.organismes_crud import OrganismeCRUD
from app.models.organismes_model import Organisme, OrganismeUpdate
from app.api.dependencies import get_current_superadmin
from app.models.users_model import UserDisplay

router = APIRouter(prefix="/organismes", tags=["Organismes"])

# Initialiser le CRUD
crud = OrganismeCRUD()


from app.api.dependencies import get_current_superadmin

@router.post("/", response_model=dict)
async def create_organisme(org: Organisme, user: UserDisplay = Depends(get_current_superadmin)):
    """
    Créer un organisme, disponible uniquement aux superadmins.
    """
    result = crud.create_organisme(org.dict())
    return result


@router.get("/", response_model=List[dict])
async def list_organismes(user=Depends(get_current_superadmin)):
    """
    Retourne tous les organismes.
    """
    try:
        return crud.list_organismes()
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{org_id}", response_model=dict)
async def get_organisme(org_id: str, user=Depends(get_current_superadmin)):
    """
    Retourne un organisme par ID.
    """
    try:
        org = crud.get_organisme(org_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organisme non trouvé")
        return org
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{org_id}", response_model=dict)
async def update_organisme(org_id: str, update_data: OrganismeUpdate, user=Depends(get_current_superadmin)):
    """
    Met à jour un organisme.
    """
    try:
        updated = crud.update_organisme(org_id, update_data)
        return updated
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{org_id}", response_model=dict)
async def delete_organisme(org_id: str, user=Depends(get_current_superadmin)):
    """
    Supprime un organisme.
    """
    try:
        result = crud.delete_organisme(org_id)
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Organisme non trouvé")
        return {"message": "Organisme supprimé"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
