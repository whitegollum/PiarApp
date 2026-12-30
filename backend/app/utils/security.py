"""Utilidades de criptografía y seguridad"""
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.config import settings

# Configurar contexto de hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Claves de sesión que han estado escritas en el repositorio, que es público. No quites ninguna:
# siguen en el historial
CLAVES_PUBLICADAS = frozenset({
    "tu-clave-secreta-aqui",
    "tu-clave-secreta-aqui-cambiar-en-produccion",
    "tu_clave_secreta_super_segura_aqui",
    "change_this_in_production_secret_key",
    "solo-para-pruebas",
    "solo-para-pruebas-en-local-no-usar-en-produccion",
})
LONGITUD_MINIMA_CLAVE = 32

logger = logging.getLogger(__name__)


def problema_de_clave(clave: str) -> Optional[str]:
    """Por qué no sirve una clave de sesión, o None si sirve. Nunca incluye la clave."""
    clave = clave.strip()
    if not clave:
        return "está vacía"
    if clave in CLAVES_PUBLICADAS:
        return "es una de las que están publicadas en el repositorio"
    if len(clave) < LONGITUD_MINIMA_CLAVE:
        return f"tiene menos de {LONGITUD_MINIMA_CLAVE} caracteres"
    return None


def comprobar_clave_de_sesion() -> None:
    """Impide arrancar con una clave insegura. Con SQLite, que es desarrollo, solo avisa."""
    problema = problema_de_clave(settings.secret_key)
    if not problema:
        return

    mensaje = (
        f"SECRET_KEY {problema}: cualquiera podría entrar como otra persona. Genera una con: "
        'python -c "import secrets; print(secrets.token_urlsafe(32))"'
    )
    if not settings.database_url.startswith("sqlite"):
        raise RuntimeError(mensaje)
    if not settings.secret_key.strip():
        settings.secret_key = secrets.token_urlsafe(LONGITUD_MINIMA_CLAVE)
        mensaje += ". Mientras tanto se usa una al azar, y las sesiones se cerrarán al reiniciar"
    logger.warning(mensaje)


class AuthUtils:
    """Utilidades de autenticación y seguridad"""
    
    @staticmethod
    def hash_password(password: str) -> str:
        """Hash una contraseña usando bcrypt"""
        return pwd_context.hash(password)
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verifica una contraseña contra su hash"""
        return pwd_context.verify(plain_password, hashed_password)
    
    @staticmethod
    def create_access_token(
        data: Dict[str, Any],
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """Crea un JWT access token"""
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(
                minutes=settings.access_token_expire_minutes
            )
        
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(
            to_encode,
            settings.secret_key,
            algorithm=settings.algorithm
        )
        return encoded_jwt
    
    @staticmethod
    def create_refresh_token(
        data: Dict[str, Any],
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """Crea un JWT refresh token"""
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(
                days=settings.refresh_token_expire_days
            )
        
        to_encode.update({"exp": expire, "type": "refresh"})
        encoded_jwt = jwt.encode(
            to_encode,
            settings.secret_key,
            algorithm=settings.algorithm
        )
        return encoded_jwt
    
    @staticmethod
    def decode_token(token: str) -> Optional[Dict[str, Any]]:
        """Decodifica un JWT token"""
        try:
            payload = jwt.decode(
                token,
                settings.secret_key,
                algorithms=[settings.algorithm]
            )
            return payload
        except JWTError:
            return None

    @staticmethod
    def generate_invitation_token() -> str:
        """Genera un token seguro para invitaciones"""
        return generate_invitation_token()


def generate_invitation_token() -> str:
    """Genera un token seguro para invitaciones"""
    return secrets.token_urlsafe(32)
