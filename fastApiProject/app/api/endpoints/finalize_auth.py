from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from app.crud.users_crud import UserCRUD
from app.core.security import verify_sessions_token, hash_password
from app.connector.connectorBDD import MongoAccess

router = APIRouter()

class FinalizeSignupRequest(BaseModel):
    token: str
    password: str

@router.post("/finalize-signup")
async def finalize_signup(data: FinalizeSignupRequest):
    # 1. Décoder le token pour récupérer l'email
    try:
        # verify_sessions_token valide le JWT et extrait le "sub" (email)
        email = verify_sessions_token(data.token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Le lien d'activation est invalide ou a expiré."
        )

    db = MongoAccess().users_collection
    
    # 2. Vérifier si l'utilisateur existe dans la base
    user = db.find_one({"email": email})
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé.")

    # 3. SÉCURITÉ : On vérifie que le compte est bien en attente de configuration
    # Si le mot de passe n'est plus "PENDING", c'est que le lien a déjà été utilisé
    if user.get("hashed_password") != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Ce compte a déjà été configuré. Veuillez vous connecter normalement."
        )

    # 4. Hacher le nouveau mot de passe définitif
    new_hashed_password = hash_password(data.password)
    
    # 5. Mise à jour finale
    # On définit le nouveau mot de passe haché
    # On passe is_configured à True (pour le login)
    # On s'assure que is_active est True (au cas où il aurait été touché)
    result = db.update_one(
        {"email": email},
        {
            "$set": {
                "hashed_password": new_hashed_password,
                "is_configured": True,
                "is_active": True
            }
        }
    )

    if result.modified_count == 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur lors de la mise à jour du compte."
        )

    return {"success": True, "message": "Votre compte a été configuré et activé avec succès !"}