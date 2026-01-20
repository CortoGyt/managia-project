import os

from fastapi import APIRouter, status, Security, BackgroundTasks
from fastapi.responses import FileResponse

from app.api.dependencies import get_current_user, check_user_role
from app.crud.prompt_crud import PromptCRUD
from app.utilitaires.utf8_fpdf import FPDF_UTF8

from datetime import datetime


router = APIRouter()
prompt_crud = PromptCRUD()


def cleanup_file(file_path: str):
    """Supprime le fichier temporaire."""
    if os.path.exists(file_path):
        os.remove(file_path)


@router.get("/create_pdf", status_code=status.HTTP_201_CREATED)
async def create_pdf(background_tasks: BackgroundTasks, current_user=Security(get_current_user)):
    """
    Crée un nouveau pdf et renvoie les détails du pdf créé.

    Args:
        current_user: L'utilisateur actuellement authentifié (utilisé pour obtenir l'email).

    Returns:
        FileResponse: Le fichier PDF à télécharger.
    """

    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    email = current_user.email
    dialogues = prompt_crud.get_prompts_by_user(email)

    print([d.get("created_at") for d in dialogues])
    
    pdf = FPDF_UTF8(format='letter')
    pdf.add_page()
    pdf.set_font("Arial", size=12)
    pdf.cell(200, 10, txt="Ceci est le document résumé de la séssion", ln=True, align='C')
    for dialogue in dialogues:
        
        pdf.set_font("Arial", size=12)
        #date
        created_at = dialogue.get("created_at")

        if isinstance(created_at, datetime):
            # Cas MongoDB : déjà un datetime
            formatted_date = created_at.strftime("%d/%m/%Y %H:%M:%S")

        elif isinstance(created_at, str):
            # Cas string ISO
            try:
                dt = datetime.fromisoformat(created_at)
                formatted_date = dt.strftime("%d/%m/%Y %H:%M:%S")
            except ValueError:
                formatted_date = created_at

        else:
            formatted_date = "Inconnue" 

        print("Dialogue:", dialogue)
        print("Created at:", created_at)
        
        pdf.multi_cell(200, 10, txt=f"Date/Heure: {formatted_date}", align='L')

        pdf.multi_cell(200, 10, txt=f"Modèle IA: {dialogue.get('modelused', 'Inconnu')}", align='L')
        pdf.multi_cell(200, 10, txt=f"Prompt: {dialogue['user_prompt']}", align='L')
        pdf.multi_cell(200, 10, txt=f"Réponse: {dialogue['generated_response']}", align='L')
        
        pdf.multi_cell(200, 5, txt="", align='L')
    # Chemin temporaire pour enregistrer le fichier PDF
    file_path = f"{email}_résumé.pdf"
    pdf.output(file_path)
    
    # Ajoute la tâche en arrière-plan pour supprimer le fichier après l'envoi
    background_tasks.add_task(cleanup_file, file_path)
    
    return FileResponse(file_path, filename=file_path, media_type='application/pdf')