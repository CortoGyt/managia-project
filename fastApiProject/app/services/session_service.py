from datetime import datetime, timedelta
from typing import List, Optional
from app.models.session_model import SessionBase, SessionDisplay, SessionUpdate
from app.crud.sessions_crud import SessionCRUD
from app.connector.connectorBDD import MongoAccess
from fastapi import HTTPException
from pydantic.v1 import validate_email
from pydantic.v1.errors import EmailError
import pandas as pd
import io

class SessionService:
    def __init__(self):
        self.crud = SessionCRUD()

    def create_session(self, session_name: str, description: Optional[str], formateur_name: str, start_time: str, file=None, current_user=None):
        try:
            start_time_dt = datetime.fromisoformat(start_time)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid datetime format. Use ISO format (YYYY-MM-DDTHH:MM:SS)")

        emails_list = []
        if file:
            content = file.file.read() if hasattr(file, 'file') else file.read()
            file_type = file.filename.split('.')[-1]
            if file_type in ['csv', 'txt']:
                emails_list = content.decode('utf-8-sig').splitlines()
            elif file_type in ['xls', 'xlsx']:
                df = pd.read_excel(io.BytesIO(content))
                emails_list = df.iloc[:, 0].tolist()

        valid_emails = []
        for email in emails_list:
            email = email.strip() if isinstance(email, str) else str(email).strip()
            if not email or email.lower() == 'nan':
                continue
            try:
                _, valid_addr = validate_email(email)
                valid_emails.append(valid_addr)
            except (EmailError, ValueError, AssertionError):
                raise HTTPException(status_code=400, detail=f"Invalid email format: {email}")

        participant_ids = []
        if valid_emails:
            mongo = MongoAccess()
            users = mongo.db["users_db"].find({"email": {"$in": valid_emails}})
            participant_ids = [str(user["_id"]) for user in users]

        session_data = SessionBase(
            session_name=session_name,
            description=description,
            formateur_name=formateur_name,
            formateur_id=str(current_user.id),
            start_time=start_time_dt,
            end_time=start_time_dt + timedelta(hours=24),
            participants=participant_ids if participant_ids else None,
            emails=valid_emails if valid_emails else None,
            organization_id=current_user.organism_id,
            group_id=current_user.group_id
        )
        new_session = self.crud.create_session(session_data)
        return SessionDisplay(**new_session)

    def get_all_sessions(self, roles: List[str], formateur_id: str):
        if any(r in roles for r in ("SuperAdmin", "Admin")):
            query = {}
        else:
            query = {"formateur_id": formateur_id}
        sessions = self.crud.get_all_sessions(query)
        return [SessionDisplay(**session) for session in sessions]

    def get_session(self, session_id: str):
        session = self.crud.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        return SessionDisplay(**session)

    def delete_session(self, session_id: str):
        deleted = self.crud.delete_session(session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Session not found")
        return {"message": "Session deleted"}

    def update_session(self, session_id: str, session_update_data: SessionUpdate):
        updated_session = self.crud.update_session(session_id, session_update_data)
        if updated_session:
            return SessionDisplay(**updated_session)
        raise HTTPException(status_code=404, detail="Session not found")
