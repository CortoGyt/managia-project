from fastapi import APIRouter, Security

from fastApiProject.app.api.dependencies import require_roles
from fastApiProject.app.models.mail_model import InviteRequest
from fastApiProject.app.services.mail_service import MailService

router = APIRouter()
mail_service = MailService()


@router.post("/invites")
def send_invite(request: InviteRequest, current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))):
    return mail_service.send_invite(email=request.email, session_name=request.session_name)
