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
        df = df.fillna("")  # Fill NaN with empty strings FIRST
        df = df.apply(lambda x: x.str.strip() if x.dtype == "object" else x)  # Trim whitespace

        # --- Forward fill Groupe (fill empty cells with previous group) ---
        df['Groupe'] = df['Groupe'].replace('', float('nan')).fillna(method='ffill').fillna('')

        # Normalize case
        df['Formateur_NOM'] = df['Formateur_NOM'].str.upper()
        df['Eleve_NOM'] = df['Eleve_NOM'].str.upper()
        df['Formateur_Prénom'] = df['Formateur_Prénom'].str.title()
        df['Eleve_Prenom'] = df['Eleve_Prenom'].str.title()
        df['Formateur_mail'] = df['Formateur_mail'].str.lower()
        df['Eleve_Mail'] = df['Eleve_Mail'].str.lower()

        # --- STEP 6: Validate emails ---
        # For both formateur and eleve emails
        df['formateur_email_error'] = ~df['Formateur_mail'].str.match(EMAIL_REGEX)
        df['email_error'] = ~df['Eleve_Mail'].str.match(EMAIL_REGEX)
        invalid_count = int((df['formateur_email_error'] | df['email_error']).sum())

        logger.info(f"CSV processed successfully: {len(df)} rows, {invalid_count} invalid emails")
        
        # --- STEP 7: Group by Groupe and consolidate formateur info ---
        # For each group, keep only the first (non-empty) formateur and collect all students
        grouped_data = []
        seen_groups = set()
        
        for _, row in df.iterrows():
            
            # Skip if no group name
            if not groupe:
                continue
            
            # If this is the first time we see this group, add the formateur info
            if groupe not in seen_groups:
                seen_groups.add(groupe)
                formateur_email = row.get('Formateur_mail', '').strip()
                if formateur_email:  # Only add if formateur has an email
                    grouped_data.append({
                        "Groupe": groupe,
                        "Formateur_NOM": row.get('Formateur_NOM', ''),
                        "Formateur_Prénom": row.get('Formateur_Prénom', ''),
                        "Formateur_mail": formateur_email,
                        "Eleve_NOM": row.get('Eleve_NOM', ''),
                        "Eleve_Prenom": row.get('Eleve_Prenom', ''),
                        "Eleve_Mail": row.get('Eleve_Mail', ''),
                        "formateur_email_error": row.get('formateur_email_error', False),
                        "email_error": row.get('email_error', False),
                        "type": "formateur"
                    })
            
            # Always add the student (if email is present)
            eleve_email = row.get('Eleve_Mail', '').strip()
            if eleve_email:
                grouped_data.append({
                    "Groupe": groupe,
                    "Formateur_NOM": "",
                    "Formateur_Prénom": "",
                    "Formateur_mail": "",
                    "Eleve_NOM": row.get('Eleve_NOM', ''),
                    "Eleve_Prenom": row.get('Eleve_Prenom', ''),
                    "Eleve_Mail": eleve_email,
                    "formateur_email_error": False,
                    "email_error": row.get('email_error', False),
                    "type": "eleve"
                })
        
        return {
            "success": True,
            "count": len(grouped_data),
            "invalid_emails": invalid_count,
            "preview": grouped_data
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
    
    La structure attendue est groupée par groupe avec un formateur par groupe et plusieurs élèves.
    Pour chaque groupe:
    - Récupère le formateur (via son organisme)
    - Crée/met à jour tous les élèves
    - Crée/met à jour le groupe avec tous les membres

    Args:
        data (List[dict]): Liste d'objets (préview data) pré-nettoyés à insérer en base.

    Returns:
        dict: Un résumé de la synchronisation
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
        group_col = db.group_db
        
        summary = {"users": 0, "groups": 0, "errors": []}
        
        # --- STEP 2: Group data by Groupe ---
        groups_dict = {}
        for row in data:
            groupe = row.get('Groupe', '').strip()
            if not groupe:
                summary["errors"].append(f"Groupe manquant dans une ligne")
                continue
            
            if groupe not in groups_dict:
                groups_dict[groupe] = {"formateur": None, "eleves": []}
            
            # Identify if this row is a formateur or eleve
            row_type = row.get('type', 'unknown')
            if row_type == 'formateur':
                groups_dict[groupe]["formateur"] = row
            elif row_type == 'eleve':
                groups_dict[groupe]["eleves"].append(row)
        
        # --- STEP 3: Process each group ---
        for groupe, group_data in groups_dict.items():
            try:
                formateur_row = group_data["formateur"]
                eleves = group_data["eleves"]
                
                # Validate that we have a formateur
                if not formateur_row:
                    summary["errors"].append(f"Groupe '{groupe}': pas de formateur trouvé")
                    continue
                
                formateur_email = formateur_row.get('Formateur_mail', '').strip().lower()
                if not validate_email(formateur_email):
                    summary["errors"].append(f"Groupe '{groupe}': email formateur invalide: {formateur_email}")
                    continue
                
                # Find formateur in users_db to get organism_id
                formateur = users_col.find_one({"email": formateur_email})
                if not formateur:
                    summary["errors"].append(f"Groupe '{groupe}': formateur {formateur_email} n'existe pas. Veuillez créer le formateur d'abord.")
                    continue
                
                org_id = formateur.get('organism_id')
                if not org_id:
                    summary["errors"].append(f"Groupe '{groupe}': formateur n'a pas d'organisme assigné")
                    continue
                
                # --- STEP 4: Add all users (formateur + eleves) to the group ---
                group_user_ids = [str(formateur['_id'])]
                
                for eleve_row in eleves:
                    eleve_email = eleve_row.get('Eleve_Mail', '').strip().lower()
                    
                    if not eleve_email:
                        summary["errors"].append(f"Groupe '{groupe}': email élève manquant")
                        continue
                    
                    if not validate_email(eleve_email):
                        summary["errors"].append(f"Groupe '{groupe}': email élève invalide: {eleve_email}")
                        continue
                    
                    try:
                        # Find or create eleve
                        eleve = users_col.find_one({"email": eleve_email})
                        if not eleve:
                            new_eleve = {
                                "email": eleve_email,
                                "nom": eleve_row.get('Eleve_NOM', '').strip(),
                                "prenom": eleve_row.get('Eleve_Prenom', '').strip(),
                                "organism_id": str(org_id),
                                "roles": ["Formé"],
                                "is_active": True,
                                "is_configured": False,
                                "hashed_password": "PENDING",
                                "created_at": datetime.utcnow(),
                            }
                            res_eleve = users_col.insert_one(new_eleve)
                            eleve_id = res_eleve.inserted_id
                            summary["users"] += 1
                        else:
                            eleve_id = eleve['_id']
                        
                        group_user_ids.append(str(eleve_id))
                    except Exception as e:
                        logger.error(f"Error creating/getting eleve {eleve_email} for groupe {groupe}: {e}")
                        summary["errors"].append(f"Groupe '{groupe}': erreur création élève {eleve_email}")
                        continue
                
                # --- STEP 5: Create/update group with all members ---
                try:
                    group_update = group_col.update_one(
                        {"nom_identifiant": groupe},
                        {
                            "$setOnInsert": {
                                "organism_id": str(org_id),
                                "created_at": datetime.utcnow()
                            },
                            "$set": {
                                "membres": group_user_ids
                            }
                        },
                        upsert=True
                    )
                    
                    if group_update.upserted_id:
                        summary["groups"] += 1
                        logger.info(f"Created group '{groupe}' with {len(group_user_ids)} members")
                    else:
                        logger.info(f"Updated group '{groupe}' with {len(group_user_ids)} members")
                        
                except Exception as e:
                    logger.error(f"Error creating/updating group '{groupe}': {e}")
                    summary["errors"].append(f"Groupe '{groupe}': erreur groupe")
                    continue
                    
            except Exception as e:
                logger.error(f"Unexpected error processing groupe '{groupe}': {e}")
                summary["errors"].append(f"Groupe '{groupe}': erreur inattendue")
                continue
        
        logger.info(f"CSV import completed: {summary['users']} users, {summary['groups']} groups")
        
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