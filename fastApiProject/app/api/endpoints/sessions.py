import io
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Security, Form, UploadFile, File
from pydantic.v1 import validate_email
from pydantic.v1.errors import EmailError
import pandas as pd
from bson import ObjectId

from app.api.dependencies import get_current_user, require_roles
from app.models.session_model import SessionBase, SessionDisplay, SessionUpdate
from app.services.session_service import SessionService


router = APIRouter()
session_service = SessionService()


@router.post("/create_session", response_model=SessionDisplay, status_code=201)
async def create_session(
    session_name: str = Form(...),
    description: str = Form(None),
    formateur_name: str = Form(...),
    start_time: str = Form(...),
    file: UploadFile = File(None),
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    # Delegate all logic to SessionService
    # file.read() is async, so we read and wrap for sync service
    file_obj = None
    if file:
        content = await file.read()
        file.file.seek(0)
        file_obj = file
        file_obj.file = io.BytesIO(content)
    return session_service.create_session(
        session_name=session_name,
        description=description,
        formateur_name=formateur_name,
        start_time=start_time,
        file=file_obj,
        current_user=current_user
    )


@router.get("/all_session/", response_model=list[SessionDisplay])
async def read_all_session(current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))):
    return session_service.get_all_sessions(
        roles=current_user.roles,
        formateur_id=str(current_user.id)
    )


@router.get("/get/{session_id}", response_model=SessionDisplay)
async def get_session(session_id: str, current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))):
    return session_service.get_session(session_id)


@router.delete("/delete/{session_id}")
async def delete_session(session_id: str, current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))):
    return session_service.delete_session(session_id)


@router.put("/update/{session_id}", response_model=SessionDisplay)
async def update_session(session_id: str, session_update_data: SessionUpdate, current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))):
    return session_service.update_session(session_id, session_update_data)
