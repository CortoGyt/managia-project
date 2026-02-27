from fastapi import APIRouter, UploadFile, File, HTTPException, status, Body
from typing import List
import pandas as pd
import io
from datetime import datetime
from app.connector.connectorBDD import MongoAccess
from app.core.constants import EMAIL_REGEX, CSV_REQUIRED_COLUMNS, MAX_FILE_SIZE_BYTES
from app.core.logger import get_logger
from app.core.validators import validate_email

router = APIRouter()
mongo_access = MongoAccess()
logger = get_logger(__name__)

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
    # --- STEP 1: Validate file format ---
    if not file.filename or not file.filename.endswith('.csv'):
        logger.warning(f"Invalid file format: {file.filename}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le fichier doit être au format .csv"
        )

    # --- STEP 2: Validate file size ---
    content = await file.read()
    if len(content) > MAX_FILE_SIZE_BYTES:
        logger.warning(f"File too large: {len(content)} bytes")
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Fichier trop volumineux (max {MAX_FILE_SIZE_BYTES / 1024 / 1024}MB)"
        )

    try:
        # --- STEP 3: Parse CSV with proper encoding ---
        try:
            df = pd.read_csv(io.BytesIO(content), encoding='utf-8-sig')
        except UnicodeDecodeError:
            logger.error("CSV encoding error - UTF-8 expected")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Encodage non supporté. UTF-8 requis (avec ou sans BOM)"
            )
        except pd.errors.EmptyDataError:
            logger.error("CSV is empty")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Le fichier CSV est vide"
            )
        except pd.errors.ParserError as e:
            logger.error(f"CSV parsing error: {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Erreur de format CSV: {str(e)[:100]}"
            )

        # --- STEP 4: Validate required columns ---
        missing = [c for c in CSV_REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            logger.warning(f"Missing columns in CSV: {missing}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Colonnes manquantes : {', '.join(missing)}"
            )

        # --- STEP 5: Clean data ---
        df = df.dropna(how='all')  # Remove completely empty rows
        df = df.apply(lambda x: x.str.strip() if x.dtype == "object" else x)  # Trim whitespace

        # Normalize case
        df['Formateur_NOM'] = df['Formateur_NOM'].str.upper()
        df['Eleve_NOM'] = df['Eleve_NOM'].str.upper()
        df['Formateur_Prénom'] = df['Formateur_Prénom'].str.title()
        df['Eleve_Prenom'] = df['Eleve_Prenom'].str.title()
        df['Formateur_mail'] = df['Formateur_mail'].str.lower()
        df['Eleve_Mail'] = df['Eleve_Mail'].str.lower()

        # --- STEP 6: Validate emails ---
        df['email_error'] = ~df['Eleve_Mail'].str.match(EMAIL_REGEX)
        invalid_count = int(df['email_error'].sum())

        logger.info(f"CSV processed successfully: {len(df)} rows, {invalid_count} invalid emails")
        
        return {
            "success": True,
            "count": len(df),
            "invalid_emails": invalid_count,
            "preview": df.to_dict(orient='records')
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Unexpected error processing CSV")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail="Erreur serveur lors du traitement du fichier"
        )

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
    # --- STEP 1: Validate input ---
    if not data:
        logger.warning("Empty data provided for import")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Les données d'import ne peuvent pas être vides"
        )

    try:
        db = mongo_access.db
        users_col = db.users_db
        org_col = db.organismes_db
        group_col = db.group_db
        
        summary = {"users": 0, "orgs": 0, "groups": 0, "errors": []}
        
        # --- STEP 2: Process each row ---
        for idx, row in enumerate(data):
            try:
                # Validate required fields
                organisme = row.get('Organisme', '').strip()
                if not organisme:
                    summary["errors"].append(f"Row {idx}: organisation manquante")
                    continue

                # --- 2.1. Create/get organisation ---
                try:
                    org_doc = org_col.find_one({"nom": organisme})
                    if not org_doc:
                        res = org_col.insert_one({"nom": organisme, "created_at": datetime.utcnow()})
                        org_id = res.inserted_id
                        summary["orgs"] += 1
                    else:
                        org_id = org_doc['_id']
                except Exception as e:
                    logger.error(f"Error creating/getting organisation row {idx}: {e}")
                    summary["errors"].append(f"Row {idx}: erreur organisation")
                    continue

                # --- 2.2. Create/get users (trainer and student) ---
                current_row_user_ids = []
                user_mappings = [
                    {
                        "email": row.get('Formateur_mail', '').strip().lower(), 
                        "nom": row.get('Formateur_NOM', '').strip(), 
                        "role": "Formateur-int"
                    },
                    {
                        "email": row.get('Eleve_Mail', '').strip().lower(), 
                        "nom": row.get('Eleve_NOM', '').strip(), 
                        "role": "Formé"
                    }
                ]

                for user_info in user_mappings:
                    email = user_info["email"]
                    
                    # Skip if email is missing
                    if not email:
                        continue
                    
                    # Validate email format
                    if not validate_email(email):
                        logger.warning(f"Row {idx}: Invalid email format: {email}")
                        summary["errors"].append(f"Row {idx}: email invalide {email}")
                        continue
                    
                    try:
                        user = users_col.find_one({"email": email})
                        if not user:
                            new_user = {
                                "email": email,
                                "nom": user_info["nom"],
                                "organism_id": str(org_id),
                                "roles": [user_info["role"]],
                                "is_active": True,
                                "is_configured": False,
                                "hashed_password": "PENDING",
                                "created_at": datetime.utcnow(),
                            }
                            res_u = users_col.insert_one(new_user)
                            u_id = res_u.inserted_id
                            summary["users"] += 1
                        else:
                            u_id = user['_id']
                        
                        current_row_user_ids.append(u_id)
                    except Exception as e:
                        logger.error(f"Error creating/getting user row {idx} email {email}: {e}")
                        summary["errors"].append(f"Row {idx}: erreur utilisateur {email}")
                        continue

                # --- 2.3. Create/update group ---
                groupe = row.get('Groupe', '').strip()
                if groupe:
                    try:
                        group_update = group_col.update_one(
                            {"nom_identifiant": groupe},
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
                    except Exception as e:
                        logger.error(f"Error creating/updating group row {idx}: {e}")
                        summary["errors"].append(f"Row {idx}: erreur groupe")

            except Exception as e:
                logger.error(f"Unexpected error processing row {idx}: {e}")
                summary["errors"].append(f"Row {idx}: erreur inattendue")

        logger.info(f"CSV import completed: {summary['users']} users, {summary['orgs']} orgs, {summary['groups']} groups")
        
        return {
            "success": True, 
            "message": "Synchronisation terminée", 
            "details": summary
        }
        
    except Exception as e:
        logger.exception("Critical error during CSV import")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur serveur lors de l'import"
        )