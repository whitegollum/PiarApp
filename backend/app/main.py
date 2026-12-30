from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import os
import logging
import mimetypes

from app.config import settings
from app.utils.errores import Conflicto, ReglaIncumplida
from app.utils.security import comprobar_clave_de_sesion

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Importar modelos para que SQLAlchemy los registre (necesario para Alembic
# y para metadata.sorted_tables usado por export/import lógico)
from app.models import usuario, club, socio, miembro_club, evento, noticia, votacion, invitacion, token_google, asistencia, comentario, instalacion, documentacion_reglamentaria, system_config, producto, alerta, tareas_comunitarias, canal, invitado, sso_codigo, camara
from app.agent import models as agent_models  # noqa: F401


# Lifespan events para iniciar/detener el scheduler
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gestionar ciclo de vida de la aplicación"""
    # Startup: comprobar la clave, aplicar migraciones de esquema (Alembic) e iniciar scheduler
    logger.info("🚀 Iniciando aplicación...")
    comprobar_clave_de_sesion()

    # Si fallan, la aplicación no arranca: con el esquema a medias fallaría más tarde y peor
    from app.database.migrations import run_migrations
    run_migrations()

    try:
        from app.services.scheduler_service import SchedulerService
        SchedulerService.start()
        logger.info("✅ Scheduler de tareas programadas iniciado")
    except Exception as e:
        logger.error(f"❌ Error al iniciar scheduler: {e}")
    
    yield
    
    # Shutdown: Detener scheduler
    logger.info("🛑 Deteniendo aplicación...")
    
    try:
        from app.services.scheduler_service import SchedulerService
        SchedulerService.shutdown()
        logger.info("✅ Scheduler detenido correctamente")
    except Exception as e:
        logger.error(f"❌ Error al detener scheduler: {e}")


# Crear aplicación FastAPI
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="API de Gestión de Clubs de Aeromodelismo",
    debug=settings.debug,
    lifespan=lifespan
)

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Importar rutas
from app.routes import auth, clubes, socios, noticias, eventos, votaciones, instalaciones, documentacion, productos, dashboard, alertas, admin, tareas_comunitarias, canales, afiliacion, uploads, invitados, sso, camaras
from app.agent.router import router as agent_chat_router
from app.agent.admin_router import router as agent_admin_router

# Incluir routers
app.include_router(auth.router, prefix="/api/auth", tags=["Autenticación"])
app.include_router(clubes.router, prefix="/api/clubes", tags=["Clubes"])
app.include_router(socios.router, prefix="/api/socios", tags=["Socios"])
app.include_router(noticias.router, prefix="/api", tags=["Noticias"])
app.include_router(eventos.router, prefix="/api", tags=["Eventos"])
app.include_router(votaciones.router, prefix="/api/votaciones", tags=["Votaciones"])
app.include_router(instalaciones.router, prefix="/api", tags=["Instalaciones"]) # Updated prefix to match internal route definitions
app.include_router(documentacion.router, prefix="/api/documentacion", tags=["Documentación"])
app.include_router(productos.router, prefix="/api", tags=["Productos"])
app.include_router(admin.router, prefix="/api/admin", tags=["Administración"])
app.include_router(agent_chat_router, prefix="/api", tags=["Chat"])
app.include_router(agent_admin_router, prefix="/api/admin", tags=["Agent Admin"])
app.include_router(dashboard.router, prefix="/api", tags=["Dashboard"])
app.include_router(alertas.router, prefix="/api", tags=["Alertas"])
app.include_router(tareas_comunitarias.router, prefix="/api/clubes", tags=["Tareas Comunitarias"])
app.include_router(canales.router, prefix="/api/clubes", tags=["Canales"])
app.include_router(camaras.router, prefix="/api/clubes", tags=["Cámaras"])
app.include_router(invitados.router, prefix="/api", tags=["Invitados"])
app.include_router(afiliacion.router)  # SIN prefix /api — sirve HTML público
app.include_router(uploads.router, prefix="/api", tags=["Uploads"])
app.include_router(sso.router, prefix="/api/sso", tags=["Acceso a Robots"])

# Servir archivos subidos como estáticos
_uploads_path = os.path.abspath(settings.upload_folder)
os.makedirs(_uploads_path, exist_ok=True)


# Python no lo conoce hasta la 3.13 y lo serviría como texto
mimetypes.add_type("image/webp", ".webp")


class ArchivosSubidos(StaticFiles):
    """Lo sube cualquier usuario: nada de esta carpeta puede ejecutar código en nuestro dominio."""

    async def get_response(self, path, scope):
        respuesta = await super().get_response(path, scope)
        respuesta.headers["Content-Security-Policy"] = "sandbox; default-src 'none'"
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        return respuesta


app.mount("/uploads", ArchivosSubidos(directory=_uploads_path), name="uploads")


@app.get("/")
async def root():
    """Endpoint raíz de la API"""
    return {
        "message": "Bienvenido a PiarAPP - Gestión de Clubs de Aeromodelismo",
        "version": settings.app_version,
        "docs": "/docs"
    }


@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": settings.app_name}


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    """Handle Pydantic validation errors with detailed information"""
    # No volver a leer request.body(): ya se ha consumido y la espera no termina nunca.
    # Tampoco se registran los valores recibidos, que pueden incluir contraseñas.
    errores = exc.errors()
    logger.error(
        "Validation error on %s %s: %s",
        request.method,
        request.url.path,
        [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in errores],
    )

    # Sin "input": si falta un campo es el cuerpo entero, con sus contraseñas o direcciones con clave.
    # jsonable_encoder: los errores de validadores propios incluyen excepciones en "ctx"
    sin_valores = [{k: v for k, v in e.items() if k != "input"} for e in errores]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(sin_valores)})


@app.exception_handler(ReglaIncumplida)
async def regla_incumplida_handler(request, exc: ReglaIncumplida):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(Conflicto)
async def conflicto_handler(request, exc: Conflicto):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Global exception handler"""
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Error interno del servidor"}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
