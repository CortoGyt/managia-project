import os
from fastapi import APIRouter, status, Security, BackgroundTasks
from fastapi.responses import FileResponse
from fastApiProject.app.api.dependencies import require_roles
from fastApiProject.app.models.facture_model import FactureCreate
from fastApiProject.app.services.facture_service import FactureService

router = APIRouter()
facture_service = FactureService()


def cleanup_file(file_path: str):
    if os.path.exists(file_path):
        os.remove(file_path)


@router.post("/pdf", status_code=201)
async def create_facture_pdf(
    background_tasks: BackgroundTasks,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur")),
    facture_data: FactureCreate = None
):
    facture, file_path = facture_service.create_and_generate_pdf(
        emetteur_id=current_user.organism_id,
        client_slug=facture_data.client_slug,
        lignes=[l.model_dump() for l in facture_data.lignes],
    )
    background_tasks.add_task(cleanup_file, file_path)
    return FileResponse(file_path, filename=f"facture_{facture['numero']}.pdf", media_type="application/pdf")
