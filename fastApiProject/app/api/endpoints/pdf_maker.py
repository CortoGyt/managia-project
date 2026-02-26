import os
from datetime import datetime
from fastapi import APIRouter, status, Security, BackgroundTasks
from fastapi.responses import FileResponse

from app.api.dependencies import get_current_user, check_user_role
from app.crud.prompt_crud import PromptCRUD
from app.utilitaires.utf8_fpdf import FPDF_UTF8
from app.connector.eden_client import EdenAIClient  

router = APIRouter()

# 1. On instancie le client
eden_client = EdenAIClient()
# 2. On l'injecte impérativement dans le CRUD
prompt_crud = PromptCRUD(eden_client) 

def cleanup_file(file_path: str):
    """
    Supprime un fichier temporaire du serveur après son utilisation.

    Généralement appelé comme tâche de fond par FastAPI pour s'assurer que les PDF
    générés ne saturent pas le stockage local après avoir été servis à l'utilisateur.

    Args:
        file_path (str): Le chemin relatif ou absolu du fichier à supprimer.
    """
    if os.path.exists(file_path):
        os.remove(file_path)

@router.get("/create_pdf", status_code=status.HTTP_201_CREATED)
async def create_pdf(background_tasks: BackgroundTasks, current_user=Security(get_current_user)):
    """
    Génère un document PDF récapitulant l'historique des échanges IA de l'utilisateur.

    La fonction récupère tous les prompts et réponses associés à l'email de l'utilisateur,
    formate les dates (gestion des objets datetime et des strings ISO), et construit 
    un PDF structuré avec une ligne de séparation entre chaque dialogue.

    Args:
        background_tasks (BackgroundTasks): Service FastAPI pour exécuter le nettoyage du fichier après l'envoi.
        current_user (User): L'utilisateur authentifié (tous rôles autorisés).

    Raises:
        HTTPException: Si l'utilisateur n'a pas les droits d'accès nécessaires.
        HTTPException: En cas d'erreur lors de la récupération des données ou de la génération du fichier.

    Returns:
        FileResponse: Le fichier PDF généré avec un nom de téléchargement daté.
    """
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    
    email = current_user.email
    # On récupère les données
    dialogues = prompt_crud.get_prompts_by_user(email)

    pdf = FPDF_UTF8(format='letter')
    pdf.add_page()
    pdf.set_font("Arial", size=12)
    pdf.cell(200, 10, txt="Résumé de votre session Manag'IA", ln=True, align='C')
    pdf.ln(10) # Un peu d'espace

    for dialogue in dialogues:
        pdf.set_font("Arial", size=10)
        
        # --- Gestion de la Date ---
        created_at = dialogue.get("created_at")
        if isinstance(created_at, datetime):
            formatted_date = created_at.strftime("%d/%m/%Y %H:%M:%S")
        elif isinstance(created_at, str):
            try:
                dt = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                formatted_date = dt.strftime("%d/%m/%Y %H:%M:%S")
            except ValueError:
                formatted_date = created_at
        else:
            formatted_date = "Inconnue" 

        # --- Écriture dans le PDF ---
        pdf.set_text_color(100, 100, 100)
        pdf.multi_cell(200, 8, txt=f"Date: {formatted_date} | Modèle: {dialogue.get('modelused', 'Inconnu')}", align='L')
        
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Arial", "B", 11)
        pdf.multi_cell(200, 8, txt=f"Prompt: {dialogue.get('user_prompt', 'N/A')}", align='L')
        
        pdf.set_font("Arial", size=11)
        # On utilise .get() pour éviter les erreurs si une clé manque
        pdf.multi_cell(200, 8, txt=f"Réponse: {dialogue.get('generated_response', 'N/A')}", align='L')
        
        pdf.ln(5)
        pdf.line(15, pdf.get_y(), 195, pdf.get_y()) # Ligne de séparation
        pdf.ln(5)

    # Nom du fichier sécurisé
    safe_email = email.replace("@", "_").replace(".", "_")
    file_path = f"{safe_email}_resume.pdf"
    
    pdf.output(file_path)
    background_tasks.add_task(cleanup_file, file_path)
    
    return FileResponse(file_path, filename=f"ManagIA_Resume_{datetime.now().strftime('%Y%m%d')}.pdf", media_type='application/pdf')