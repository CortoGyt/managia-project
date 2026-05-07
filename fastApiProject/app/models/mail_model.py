import re
from pydantic import BaseModel, Field, field_validator


class InviteRequest(BaseModel):
    email: str = Field(..., description="Email address of the invitee")
    session_name: str = Field(..., description="Name of the session to invite the user to")

    @field_validator('email')
    def validate_email(cls, value):
        """Validates that the email address has a correct format."""
        email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if not re.match(email_regex, value):
            raise ValueError(f"{value} n'est pas une adresse email valide")
        return value