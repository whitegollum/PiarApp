"""esquema inicial

Crea las tablas tal como eran en esta revisión. Están escritas aquí, y no se toman de
los modelos, porque los modelos cambian: si se usaran, una base de datos nueva nacería
ya con las columnas que añaden las migraciones siguientes, y estas fallarían.
NO se modifica: cualquier cambio de esquema va en una migración nueva.

Usa create_all, que se salta las tablas que ya existen, para poder adoptar una base de
datos de desarrollo anterior a Alembic.

A partir de aquí, las nuevas migraciones se generan con:
    alembic revision --autogenerate -m "descripcion"

Revision ID: 0001_initial
Revises:
Create Date: 2026-06-10
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

metadata = sa.MetaData()

sa.Table(
    "system_config", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("smtp_server", sa.String(length=255)),
    sa.Column("smtp_port", sa.Integer()),
    sa.Column("smtp_username", sa.String(length=255)),
    sa.Column("smtp_password", sa.String(length=255)),
    sa.Column("smtp_from_email", sa.String(length=255)),
    sa.Column("smtp_use_tls", sa.Boolean()),
    sa.Column("smtp_use_ssl", sa.Boolean()),
    sa.Column("frontend_url", sa.String(length=255)),
    sa.Column("backup_automatico_habilitado", sa.Boolean()),
    sa.Column("backup_frecuencia_dias", sa.Integer()),
    sa.Column("backup_max_archivos", sa.Integer()),
    sa.Column("backup_ultimo_ejecutado", sa.DateTime()),
    sa.Column("aliexpress_banner_url", sa.String(length=500)),
    sa.Column("aliexpress_redirect_enabled", sa.Boolean()),
    sa.Index("ix_system_config_id", "id"),
)

sa.Table(
    "usuarios", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("email", sa.String(length=255), nullable=False),
    sa.Column("nombre_completo", sa.String(length=255), nullable=False),
    sa.Column("contraseña_hash", sa.String(length=255)),
    sa.Column("google_id", sa.String(length=255)),
    sa.Column("google_email", sa.String(length=255)),
    sa.Column("google_photo_url", sa.Text()),
    sa.Column("email_verificado", sa.Boolean()),
    sa.Column("activo", sa.Boolean()),
    sa.Column("es_superadmin", sa.Boolean()),
    sa.Column("dos_fa_habilitado", sa.Boolean()),
    sa.Column("dos_fa_secret", sa.String(length=255)),
    sa.Column("reset_token", sa.String(length=255)),
    sa.Column("reset_token_expires", sa.DateTime()),
    sa.Column("fecha_creacion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("ultimo_login", sa.DateTime()),
    sa.Column("fecha_actualizacion", sa.DateTime()),
    sa.Column("notifications_enabled", sa.Boolean()),
    sa.Column("email_digest", sa.String(length=20)),
    sa.Column("dark_mode", sa.Boolean()),
    sa.Column("language", sa.String(length=5)),
    sa.UniqueConstraint("google_id"),
    sa.Index("ix_usuarios_email", "email", unique=True),
    sa.Index("ix_usuarios_id", "id"),
    sa.Index("ix_usuarios_reset_token", "reset_token"),
)

sa.Table(
    "agent_config", metadata,
    sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
    sa.Column("provider", sa.String(length=50), nullable=False),
    sa.Column("model_id", sa.String(length=100), nullable=False),
    sa.Column("max_tokens", sa.Integer()),
    sa.Column("temperature", sa.Integer()),
    sa.Column("enabled", sa.Boolean()),
    sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("updated_by", sa.Integer(), sa.ForeignKey("usuarios.id")),
)

sa.Table(
    "clubes", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("slug", sa.String(length=100), nullable=False),
    sa.Column("nombre", sa.String(length=255), nullable=False),
    sa.Column("descripcion", sa.Text()),
    sa.Column("logo_url", sa.Text()),
    sa.Column("color_primario", sa.String(length=7)),
    sa.Column("color_secundario", sa.String(length=7)),
    sa.Column("color_acento", sa.String(length=7)),
    sa.Column("favicon_url", sa.Text()),
    sa.Column("pais", sa.String(length=100)),
    sa.Column("region", sa.String(length=100)),
    sa.Column("latitud", sa.Float()),
    sa.Column("longitud", sa.Float()),
    sa.Column("email_contacto", sa.String(length=255)),
    sa.Column("telefono", sa.String(length=20)),
    sa.Column("sitio_web", sa.String(length=255)),
    sa.Column("redes_sociales", sa.JSON()),
    sa.Column("zona_horaria", sa.String(length=50)),
    sa.Column("idioma_por_defecto", sa.String(length=10)),
    sa.Column("rtsp_url", sa.String(length=500)),
    sa.Column("ayuda_documentacion_md", sa.Text()),
    sa.Column("alertas_documentacion_enabled", sa.Boolean()),
    sa.Column("alertas_doc_ausente_enabled", sa.Boolean(), server_default="1"),
    sa.Column("alertas_dias_aviso_previo", sa.Integer()),
    sa.Column("alertas_dias_critico", sa.Integer()),
    sa.Column("estado", sa.String(length=20)),
    sa.Column("creador_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("token_qr", sa.String(length=36)),
    sa.Column("settings", sa.JSON()),
    sa.Column("fecha_creacion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_actualizacion", sa.DateTime()),
    sa.Index("ix_clubes_id", "id"),
    sa.Index("ix_clubes_slug", "slug", unique=True),
    sa.Index("ix_clubes_token_qr", "token_qr", unique=True),
)

sa.Table(
    "documentacion_reglamentaria", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("rc_numero", sa.String(length=100)),
    sa.Column("rc_fecha_emision", sa.DateTime()),
    sa.Column("rc_fecha_vencimiento", sa.DateTime()),
    sa.Column("rc_archivo", sa.LargeBinary()),
    sa.Column("rc_archivo_nombre", sa.String(length=255)),
    sa.Column("rc_archivo_mime", sa.String(length=100)),
    sa.Column("carnet_numero", sa.String(length=100)),
    sa.Column("carnet_fecha_emision", sa.DateTime()),
    sa.Column("carnet_fecha_vencimiento", sa.DateTime()),
    sa.Column("carnet_archivo", sa.LargeBinary()),
    sa.Column("carnet_archivo_nombre", sa.String(length=255)),
    sa.Column("carnet_archivo_mime", sa.String(length=100)),
    sa.Column("fecha_creacion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_actualizacion", sa.DateTime()),
    sa.Index("ix_documentacion_reglamentaria_id", "id"),
    sa.Index("ix_documentacion_reglamentaria_usuario_id", "usuario_id"),
)

sa.Table(
    "token_google", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("access_token", sa.Text(), nullable=False),
    sa.Column("refresh_token", sa.Text()),
    sa.Column("expires_at", sa.DateTime(), nullable=False),
    sa.Column("scope", sa.String(length=255)),
    sa.Column("token_type", sa.String(length=20)),
    sa.Column("fecha_actualizacion", sa.DateTime(), server_default=sa.func.now()),
    sa.UniqueConstraint("usuario_id"),
    sa.Index("ix_token_google_id", "id"),
)

sa.Table(
    "alertas", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("tipo", sa.String(length=50), nullable=False),
    sa.Column("subtipo", sa.String(length=50)),
    sa.Column("severidad", sa.String(length=20), nullable=False),
    sa.Column("titulo", sa.String(length=255), nullable=False),
    sa.Column("descripcion", sa.Text()),
    sa.Column("fecha_referencia", sa.DateTime()),
    sa.Column("estado", sa.String(length=20), nullable=False),
    sa.Column("notificado_admin", sa.Boolean()),
    sa.Column("fecha_notificacion_admin", sa.DateTime()),
    sa.Column("notificado_usuario", sa.Boolean()),
    sa.Column("fecha_notificacion_usuario", sa.DateTime()),
    sa.Column("ultimo_email_enviado", sa.DateTime()),
    sa.Column("fecha_creacion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_actualizacion", sa.DateTime()),
    sa.Column("fecha_resolucion", sa.DateTime()),
    sa.Column("resuelto_por_id", sa.Integer(), sa.ForeignKey("usuarios.id")),
    sa.Index("ix_alertas_club_id", "club_id"),
    sa.Index("ix_alertas_id", "id"),
    sa.Index("ix_alertas_tipo", "tipo"),
    sa.Index("ix_alertas_usuario_id", "usuario_id"),
)

sa.Table(
    "canal_ocupaciones", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("canal_numero", sa.Integer(), nullable=False),
    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("en_vuelo", sa.Boolean(), nullable=False),
    sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    sa.Index("ix_canal_ocupaciones_club_id", "club_id"),
    sa.Index("ix_canal_ocupaciones_id", "id"),
)

sa.Table(
    "chat_sessions", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("user_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id")),
    sa.Column("title", sa.String(length=200)),
    sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("archived", sa.Boolean()),
    sa.Index("ix_chat_sessions_club_id", "club_id"),
    sa.Index("ix_chat_sessions_id", "id"),
    sa.Index("ix_chat_sessions_user_id", "user_id"),
)

sa.Table(
    "contrasena_instalaciones", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("codigo", sa.String(length=100), nullable=False),
    sa.Column("descripcion", sa.String(length=255)),
    sa.Column("creado_por_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("fecha_creacion", sa.DateTime(timezone=True), server_default=sa.func.now()),
    sa.Column("activa", sa.Boolean()),
    sa.Index("ix_contrasena_instalaciones_club_id", "club_id"),
    sa.Index("ix_contrasena_instalaciones_id", "id"),
)

sa.Table(
    "eventos", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("nombre", sa.String(length=255), nullable=False),
    sa.Column("descripcion", sa.Text()),
    sa.Column("tipo", sa.String(length=50)),
    sa.Column("fecha_inicio", sa.DateTime(), nullable=False),
    sa.Column("fecha_fin", sa.DateTime()),
    sa.Column("hora_inicio", sa.String(length=10)),
    sa.Column("hora_fin", sa.String(length=10)),
    sa.Column("ubicacion", sa.String(length=255)),
    sa.Column("aforo_maximo", sa.Integer()),
    sa.Column("requisitos", sa.JSON()),
    sa.Column("contacto_responsable_id", sa.Integer(), sa.ForeignKey("usuarios.id")),
    sa.Column("estado", sa.String(length=20)),
    sa.Column("imagen_url", sa.Text()),
    sa.Column("permite_comentarios", sa.Boolean()),
    sa.Column("fecha_creacion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_actualizacion", sa.DateTime()),
    sa.Index("ix_eventos_club_id", "club_id"),
    sa.Index("ix_eventos_id", "id"),
)

sa.Table(
    "invitaciones", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("email", sa.String(length=255), nullable=False),
    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id")),
    sa.Column("rol", sa.String(length=50), nullable=False),
    sa.Column("nombre_completo", sa.String(length=255)),
    sa.Column("token", sa.String(length=255), nullable=False),
    sa.Column("estado", sa.String(length=20), nullable=False),
    sa.Column("creado_por_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("fecha_creacion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_vencimiento", sa.DateTime(), nullable=False),
    sa.Column("fecha_aceptacion", sa.DateTime()),
    sa.Index("ix_invitaciones_club_id", "club_id"),
    sa.Index("ix_invitaciones_email", "email"),
    sa.Index("ix_invitaciones_id", "id"),
    sa.Index("ix_invitaciones_token", "token", unique=True),
)

sa.Table(
    "invitado_sesiones", metadata,
    sa.Column("token", sa.String(length=36), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("nombre", sa.String(length=100), nullable=False),
    sa.Column("canal_numero", sa.Integer()),
    sa.Column("en_vuelo", sa.Boolean(), nullable=False),
    sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("last_active", sa.DateTime(), server_default=sa.func.now()),
    sa.Index("ix_invitado_sesiones_club_id", "club_id"),
)

sa.Table(
    "miembro_club", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("rol", sa.String(length=50), nullable=False),
    sa.Column("estado", sa.String(length=20), nullable=False),
    sa.Column("fecha_inscripcion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_aprobacion", sa.DateTime()),
    sa.Column("aprobado_por_id", sa.Integer(), sa.ForeignKey("usuarios.id")),
    sa.Column("fecha_ultimo_acceso", sa.DateTime()),
    sa.Index("ix_miembro_club_club_id", "club_id"),
    sa.Index("ix_miembro_club_id", "id"),
    sa.Index("ix_miembro_club_usuario_id", "usuario_id"),
)

sa.Table(
    "noticias", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("titulo", sa.String(length=255), nullable=False),
    sa.Column("contenido", sa.Text(), nullable=False),
    sa.Column("categoria", sa.String(length=50)),
    sa.Column("autor_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("estado", sa.String(length=20)),
    sa.Column("visible_para", sa.String(length=20)),
    sa.Column("permite_comentarios", sa.Boolean()),
    sa.Column("imagen_url", sa.Text()),
    sa.Column("fecha_creacion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_publicacion", sa.DateTime()),
    sa.Column("fecha_actualizacion", sa.DateTime()),
    sa.Column("fecha_archivado", sa.DateTime()),
    sa.Index("ix_noticias_club_id", "club_id"),
    sa.Index("ix_noticias_id", "id"),
)

sa.Table(
    "periodos_premios", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("nombre", sa.String(length=255), nullable=False),
    sa.Column("fecha_inicio", sa.DateTime(), nullable=False),
    sa.Column("fecha_fin", sa.DateTime(), nullable=False),
    sa.Column("tipo", sa.String(length=20), nullable=False),
    sa.Column("estado", sa.String(length=20), nullable=False),
    sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    sa.Index("ix_periodos_premios_club_id", "club_id"),
    sa.Index("ix_periodos_premios_id", "id"),
)

sa.Table(
    "productos_afiliacion", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("nombre", sa.String(length=255), nullable=False),
    sa.Column("descripcion", sa.Text()),
    sa.Column("categoria", sa.String(length=100)),
    sa.Column("url_afiliacion", sa.Text(), nullable=False),
    sa.Column("codigo_afiliacion", sa.String(length=100)),
    sa.Column("proveedor", sa.String(length=100)),
    sa.Column("imagen_url", sa.Text()),
    sa.Column("precio_referencia", sa.String(length=50)),
    sa.Column("activo", sa.Boolean()),
    sa.Column("orden", sa.Integer()),
    sa.Column("destacado", sa.Boolean()),
    sa.Column("clicks", sa.Integer()),
    sa.Column("fecha_creacion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_actualizacion", sa.DateTime()),
    sa.Column("creado_por_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Index("ix_productos_afiliacion_club_id", "club_id"),
    sa.Index("ix_productos_afiliacion_id", "id"),
)

sa.Table(
    "socios", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("nombre", sa.String(length=255), nullable=False),
    sa.Column("email", sa.String(length=255), nullable=False),
    sa.Column("telefono", sa.String(length=20)),
    sa.Column("fecha_nacimiento", sa.DateTime()),
    sa.Column("direccion", sa.Text()),
    sa.Column("especialidades", sa.JSON()),
    sa.Column("foto_carnet_blob", sa.LargeBinary()),
    sa.Column("foto_carnet_mime", sa.String(length=100)),
    sa.Column("foto_carnet_fecha_subida", sa.DateTime()),
    sa.Column("estado", sa.String(length=20)),
    sa.Column("fecha_alta", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_creacion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_actualizacion", sa.DateTime()),
    sa.Index("ix_socios_club_id", "club_id"),
    sa.Index("ix_socios_id", "id"),
    sa.Index("ix_socios_usuario_id", "usuario_id"),
)

sa.Table(
    "tareas_comunitarias", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("titulo", sa.String(length=255), nullable=False),
    sa.Column("descripcion", sa.Text()),
    sa.Column("puntos", sa.Integer(), nullable=False),
    sa.Column("categoria", sa.String(length=100)),
    sa.Column("prioridad", sa.String(length=20), nullable=False),
    sa.Column("fecha_limite", sa.DateTime()),
    sa.Column("max_participantes", sa.Integer()),
    sa.Column("estado", sa.String(length=20), nullable=False),
    sa.Column("motivo_rechazo", sa.Text()),
    sa.Column("creador_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime()),
    sa.Index("ix_tareas_comunitarias_club_id", "club_id"),
    sa.Index("ix_tareas_comunitarias_id", "id"),
)

sa.Table(
    "votaciones", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("titulo", sa.String(length=255), nullable=False),
    sa.Column("descripcion", sa.Text()),
    sa.Column("tipo", sa.String(length=20)),
    sa.Column("creador_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("fecha_inicio", sa.DateTime(), nullable=False),
    sa.Column("fecha_fin", sa.DateTime(), nullable=False),
    sa.Column("estado", sa.String(length=20)),
    sa.Column("visible", sa.Boolean()),
    sa.Column("anonima", sa.Boolean()),
    sa.Column("fecha_creacion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_cierre", sa.DateTime()),
    sa.Index("ix_votaciones_club_id", "club_id"),
    sa.Index("ix_votaciones_id", "id"),
)

sa.Table(
    "asistencias_eventos", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("evento_id", sa.Integer(), sa.ForeignKey("eventos.id"), nullable=False),
    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("estado", sa.String(length=20), nullable=False),
    sa.Column("fecha_registro", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("fecha_actualizacion", sa.DateTime()),
    sa.UniqueConstraint("evento_id", "usuario_id", name="uq_asistencia_evento_usuario"),
    sa.Index("ix_asistencias_eventos_id", "id"),
)

sa.Table(
    "chat_messages", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("session_id", sa.Integer(), sa.ForeignKey("chat_sessions.id"), nullable=False),
    sa.Column("role", sa.String(length=20), nullable=False),
    sa.Column("content", sa.Text(), nullable=False),
    sa.Column("tool_calls", sa.JSON()),
    sa.Column("tool_call_id", sa.String(length=100)),
    sa.Column("tokens_in", sa.Integer()),
    sa.Column("tokens_out", sa.Integer()),
    sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    sa.Index("ix_chat_messages_id", "id"),
    sa.Index("ix_chat_messages_session_id", "session_id"),
)

sa.Table(
    "comentarios", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("contenido", sa.Text(), nullable=False),
    sa.Column("fecha_creacion", sa.DateTime(timezone=True), server_default=sa.func.now()),
    sa.Column("fecha_actualizacion", sa.DateTime(timezone=True)),
    sa.Column("autor_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("noticia_id", sa.Integer(), sa.ForeignKey("noticias.id"), nullable=False),
    sa.Index("ix_comentarios_id", "id"),
)

sa.Table(
    "participantes_tarea", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("tarea_id", sa.Integer(), sa.ForeignKey("tareas_comunitarias.id"), nullable=False),
    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("fecha_inscripcion", sa.DateTime(), server_default=sa.func.now()),
    sa.Column("puntos_otorgados", sa.Boolean()),
    sa.Index("ix_participantes_tarea_id", "id"),
    sa.Index("ix_participantes_tarea_tarea_id", "tarea_id"),
    sa.Index("ix_participantes_tarea_usuario_id", "usuario_id"),
)

sa.Table(
    "premios", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("periodo_id", sa.Integer(), sa.ForeignKey("periodos_premios.id"), nullable=False),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("nombre", sa.String(length=255), nullable=False),
    sa.Column("descripcion", sa.Text()),
    sa.Column("posicion", sa.Integer(), nullable=False),
    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id")),
    sa.Column("confirmado", sa.Boolean()),
    sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    sa.Index("ix_premios_club_id", "club_id"),
    sa.Index("ix_premios_id", "id"),
    sa.Index("ix_premios_periodo_id", "periodo_id"),
)

sa.Table(
    "puntuaciones_usuario", metadata,
    sa.Column("id", sa.Integer(), primary_key=True),
    sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubes.id"), nullable=False),
    sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
    sa.Column("tarea_id", sa.Integer(), sa.ForeignKey("tareas_comunitarias.id"), nullable=False),
    sa.Column("puntos", sa.Integer(), nullable=False),
    sa.Column("fecha", sa.DateTime(), server_default=sa.func.now()),
    sa.Index("ix_puntuaciones_usuario_club_id", "club_id"),
    sa.Index("ix_puntuaciones_usuario_id", "id"),
    sa.Index("ix_puntuaciones_usuario_tarea_id", "tarea_id"),
    sa.Index("ix_puntuaciones_usuario_usuario_id", "usuario_id"),
)


def upgrade() -> None:
    metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    metadata.drop_all(bind=op.get_bind())
