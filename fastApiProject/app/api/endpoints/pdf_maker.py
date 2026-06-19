import os
from datetime import datetime
from fastapi import APIRouter, status, Security, BackgroundTasks
from fastapi.responses import FileResponse

from fastApiProject.app.api.dependencies import require_roles
from fastApiProject.app.crud.prompt_crud import PromptCRUD
from fastApiProject.app.services.pdf_service import PdfService

router = APIRouter()

prompt_crud = PromptCRUD()
pdf_service = PdfService()


def cleanup_file(file_path: str):
    if os.path.exists(file_path):
        os.remove(file_path)


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_pdf(background_tasks: BackgroundTasks, current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))):
    dialogues = prompt_crud.get_prompts_by_user(current_user.email)
    file_path = pdf_service.generate_conversation_pdf(current_user.email, dialogues)
    background_tasks.add_task(cleanup_file, file_path)

    return FileResponse(file_path, filename=f"ManagIA_Resume_{datetime.now().strftime('%Y%m%d')}.pdf", media_type='application/pdf')
