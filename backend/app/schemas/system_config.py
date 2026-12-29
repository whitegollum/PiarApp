from pydantic import BaseModel, ConfigDict, EmailStr, field_validator
from typing import Optional

class EmailConfigBase(BaseModel):
    smtp_server: str
    smtp_port: int
    smtp_username: str
    smtp_password: Optional[str] = None # Optional in update/response (hidden)
    smtp_from_email: EmailStr
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    frontend_url: str

class EmailConfigUpdate(EmailConfigBase):
    @field_validator("smtp_server", "smtp_username", "frontend_url")
    @classmethod
    def sin_espacios(cls, valor: str) -> str:
        """Al pegar se cuelan espacios, y con ellos no se encuentra el servidor."""
        return valor.strip()

class EmailConfigResponse(EmailConfigBase):
    model_config = ConfigDict(from_attributes=True)

class TestEmailRequest(BaseModel):
    to_email: EmailStr
