from pydantic import BaseModel, EmailStr, Field


class InviteRequest(BaseModel):
    email: EmailStr = Field(..., description="Email address of the invitee")
    session_name: str = Field(..., description="Name of the session to invite the user to")
