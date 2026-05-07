from fastapi import APIRouter, Security

from app.api.dependencies import require_roles
from app.models.mail_model import InviteRequest
from app.services.mail_service import MailService

router = APIRouter()
mail_service = MailService()


@router.post("/send_invite/")
def send_invite(request: InviteRequest, current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))):
    return mail_service.send_invite(email=request.email, session_name=request.session_name)
