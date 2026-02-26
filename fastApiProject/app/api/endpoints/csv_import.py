from fastapi import APIRouter, UploadFile, File, HTTPException, status, Body
from typing import List
import pandas as pd
import io
import re
from datetime import datetime
from app.connector.connectorBDD import MongoAccess

router = APIRouter()
mongo_access = MongoAccess()

# Regex pour validation d'email
EMAIL_REGEX = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"

# --- ÉTAPE 1 : L'ANALYSE (Preview) ---
@router.post("/process")
async def process_csv_for_preview(file: UploadFile = File(...)):
    """
    Analyse un fichier CSV, nettoie les données et prépare un aperçu avant l'importation.

    Args:
        file (UploadFile): Le fichier CSV téléchargé contenant les colonnes obligatoires (Organisme, Groupe, Formateur, Eleve).

    Raises:
        HTTPException: Si l'extension du fichier n'est pas .csv.
        HTTPException: Si des colonnes obligatoires sont manquantes dans le fichier.
        HTTPException: En cas d'erreur lors de la lecture ou du nettoyage des données avec Pandas.

    Returns:
        dict: Un résumé de l'analyse incluant le nombre de lignes, le nombre d'emails invalides et les données nettoyées pour l'aperçu.
    """
    if not file.filename.endswith('.csv'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le fichier doit être au format .csv"
        )

    try:
        content = await file.read()
        # utf-8-sig gère le marqueur BOM généré par le front
        df = pd.read_csv(io.BytesIO(content), encoding='utf-8-sig')

        # Validation des colonnes
        expected_columns = [
            'Organisme', 'Groupe', 'Formateur_NOM', 'Formateur_Prénom', 
            'Formateur_mail', 'Eleve_NOM', 'Eleve_Prenom', 'Eleve_Mail'
        ]
        
        missing = [c for c in expected_columns if c not in df.columns]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Colonnes manquantes : {', '.join(missing)}"
            )

        # --- NETTOYAGE PANDAS ---
        df = df.dropna(how='all') # Supprime lignes vides
        df = df.apply(lambda x: x.str.strip() if x.dtype == "object" else x) # Enlève espaces inutiles

        # Formattage de la casse
        df['Formateur_NOM'] = df['Formateur_NOM'].str.upper()
        df['Eleve_NOM'] = df['Eleve_NOM'].str.upper()
        df['Formateur_Prénom'] = df['Formateur_Prénom'].str.title()
        df['Eleve_Prenom'] = df['Eleve_Prenom'].str.title()
        df['Formateur_mail'] = df['Formateur_mail'].str.lower()
        df['Eleve_Mail'] = df['Eleve_Mail'].str.lower()

        # Validation emails
        df['email_error'] = ~df['Eleve_Mail'].str.match(EMAIL_REGEX)

        return {
            "success": True,
            "count": len(df),
            "invalid_emails": int(df['email_error'].sum()),
            "preview": df.to_dict(orient='records')
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur de lecture : {str(e)}")

@router.post("/confirm")
async def confirm_csv_import(data: List[dict] = Body(...)):
    """
    Valide et enregistre définitivement les données du CSV dans la base de données MongoDB.

    Cette fonction effectue un "upsert" (création ou mise à jour) pour les organismes, 
    les utilisateurs (formateurs et élèves) et les groupes. Elle gère également 
    l'assignation des membres aux groupes sans doublons.

    Args:
        data (List[dict]): Liste d'objets (lignes du CSV) pré-nettoyés à insérer en base.

    Raises:
        HTTPException: Si une erreur survient lors des opérations d'écriture dans MongoDB.

    Returns:
        dict: Un résumé de la synchronisation indiquant le nombre d'utilisateurs, d'organismes et de groupes créés.
    """
    try:
        db = mongo_access.db
        users_col = db.users_db
        org_col = db.organismes_db
        group_col = db.group_db
        
        summary = {"users": 0, "orgs": 0, "groups": 0}
        
        for row in data:
            # --- 1. ORGANISME ---
            org_name = row.get('Organisme')
            org_doc = org_col.find_one({"nom": org_name})
            if not org_doc:
                res = org_col.insert_one({"nom": org_name, "created_at": datetime.utcnow()})
                org_id = res.inserted_id
                summary["orgs"] += 1
            else:
                org_id = org_doc['_id']

            # --- 2. UTILISATEURS (Mapping & Upsert) ---
            current_row_user_ids = []
            user_mappings = [
                {"email": row.get('Formateur_mail'), "nom": row.get('Formateur_NOM'), "role": "Formateur-int"},
                {"email": row.get('Eleve_Mail'), "nom": row.get('Eleve_NOM'), "role": "Formé"}
            ]

            for info in user_mappings:
                if not info["email"]: continue
                
                user = users_col.find_one({"email": info["email"]})
                if not user:
                    new_u = {
                        "email": info["email"],
                        "nom": info["nom"],
                        "organism_id": str(org_id),
                        "roles": [info["role"]],
                        "is_active": True,
                        "is_configured": False,
                        "hashed_password": "PENDING",
                        "created_at": datetime.utcnow(),
                    }
                    res_u = users_col.insert_one(new_u)
                    u_id = res_u.inserted_id
                    summary["users"] += 1
                else:
                    u_id = user['_id']
                
                current_row_user_ids.append(u_id)

            # --- 3. GROUPE (Lien avec les membres) ---
            group_name = row.get('Groupe')
            if group_name:
                # On utilise $addToSet pour ajouter les membres sans doublons dans la liste
                group_update = group_col.update_one(
                    {"nom_identifiant": group_name},
                    {
                        "$setOnInsert": {
                            "organism_id": str(org_id),
                            "created_at": datetime.utcnow()
                        },
                        "$addToSet": {
                            "membres": {"$each": [str(uid) for uid in current_row_user_ids]}
                        }
                    },
                    upsert=True
                )
                
                if group_update.upserted_id:
                    summary["groups"] += 1

        return {
            "success": True, 
            "message": "Synchronisation terminée", 
            "details": summary
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))