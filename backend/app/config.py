from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    """Configuración de la aplicación desde variables de entorno"""
    
    # Aplicación
    app_name: str = "PiarAPP"
    app_version: str = "0.1.0"
    debug: bool = False
    
    # Base de datos
    database_url: str = "sqlite:///./data/piar.db"
    
    # Seguridad
    secret_key: str = ""  # firma las sesiones; al arrancar se comprueba que sea propia
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    
    # Google OAuth
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:5173/auth/google/callback"
    
    # Entrar en Robots con la cuenta de PiarApp. Sin secreto o sin dirección de vuelta, no está disponible
    sso_robots_client_secret: str = ""
    sso_robots_redirect_uri: str = ""
    sso_robots_logo_base_url: str = ""

    # Email
    smtp_server: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_sender: str = "noreply@piarapp.com"
    smtp_sender_name: str = "PiarAPP"
    smtp_use_tls: bool = True
    
    # Frontend
    frontend_url: str = "http://localhost:5173"
    
    # CORS
    cors_origins: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:5175",
    ]
    
    # Rutas
    upload_folder: str = "./uploads"
    max_upload_size: int = 5242880  # 5MB
    backup_folder: str = "./data/backups"

    # Cámaras. Sin carpeta, sus tareas no se programan
    camaras_dir: str = ""
    camaras_max_gb: float = 10
    camaras_limpieza_simulada: bool = True  # la limpieza diaria solo registra lo que borraría
    camaras_clave_cifrado: str = ""  # sin ella no se puede configurar la recogida por URL
    camaras_redes_permitidas: str = ""  # redes internas a las que puede llegar la recogida, separadas por comas
    ftp_ip_publica: str = ""  # la del servidor FTP, para enseñarla a quien configura una cámara
    
    # Autenticación
    two_factor_enabled: bool = False
    
    # Invitaciones
    invitation_token_expiry_days: int = 30
    
    # Reset de contraseña
    password_reset_token_expire_minutes: int = 60
    
    # Agent / LLM
    openai_api_key: str = ""
    agent_data_dir: str = "./data/agent"
    
    # AliExpress Affiliation
    aliexpress_banner_url: str = "https://s.click.aliexpress.com/e/_oFVB2sT?bz=300*250"
    aliexpress_redirect_enabled: bool = True
    
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )


# Instancia global de configuración
settings = Settings()

