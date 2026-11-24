import os

from app.api.dependencies import exiger_roles
from app.crud.prompt_crud import PromptCRUD
from app.services.pdf_service import PdfService
from app.utils.timezone_utils import heure_actuelle_paris
from fastapi import APIRouter, BackgroundTasks, Security, status
from fastapi.responses import FileResponse

router = APIRouter()

prompt_crud = PromptCRUD()
pdf_service = PdfService()


def nettoyer_fichier(file_path: str):
    if os.path.exists(file_path):
        os.remove(file_path)


@router.post("/", status_code=status.HTTP_201_CREATED)
async def creer_pdf(background_tasks: BackgroundTasks, current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur", "Formé"))):
    dialogues = prompt_crud.obtenir_prompts_par_utilisateur(current_user.email)
    file_path = pdf_service.generer_pdf_conversation(current_user.email, dialogues)
    background_tasks.add_task(nettoyer_fichier, file_path)

    return FileResponse(file_path, filename=f"ManagIA_Resume_{heure_actuelle_paris().strftime('%Y%m%d')}.pdf", media_type='application/pdf')
