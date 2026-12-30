"""
Servicio de Tareas Programadas (Scheduler)

Maneja tareas periódicas como:
- Generación automática de alertas de documentación
- Backups automáticos de la base de datos
"""

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timedelta, timezone
import logging
from typing import Optional

from app.database.db import SessionLocal
from app.models.system_config import SystemConfig
from app.models.club import Club
from app.services.alerta_service import AlertaService
from app.config import settings

# Configurar logger
logger = logging.getLogger(__name__)


class SchedulerService:
    """Servicio de tareas programadas"""
    
    _scheduler: Optional[BackgroundScheduler] = None
    
    @classmethod
    def start(cls):
        """Iniciar el scheduler"""
        if cls._scheduler is not None:
            logger.warning("Scheduler ya está iniciado")
            return
        
        cls._scheduler = BackgroundScheduler(timezone='Europe/Madrid')
        
        # Tarea diaria: Generar alertas para todos los clubes (a las 2:00 AM)
        cls._scheduler.add_job(
            func=cls._job_generar_alertas,
            trigger=CronTrigger(hour=2, minute=0),
            id='generar_alertas_diario',
            name='Generación diaria de alertas de documentación',
            replace_existing=True
        )
        
        # Tarea diaria: Verificar y ejecutar backups automáticos (a las 3:00 AM)
        cls._scheduler.add_job(
            func=cls._job_backups_automaticos,
            trigger=CronTrigger(hour=3, minute=0),
            id='backups_automaticos',
            name='Backups automáticos de base de datos',
            replace_existing=True
        )
        
        # Tarea diaria: Reset de canales de vuelo (a las 4:00 AM)
        cls._scheduler.add_job(
            func=cls._job_reset_canales,
            trigger=CronTrigger(hour=4, minute=0),
            id='reset_canales_diario',
            name='Reset diario de canales de vuelo',
            replace_existing=True
        )

        # Tarea diaria: Limpieza de sesiones de invitados inactivas (a las 4:30 AM)
        cls._scheduler.add_job(
            func=cls._job_limpiar_invitados,
            trigger=CronTrigger(hour=4, minute=30),
            id='limpiar_invitados_diario',
            name='Limpieza diaria de sesiones de invitados inactivas',
            replace_existing=True
        )
        
        if settings.camaras_dir:
            cls._programar_camaras(cls._scheduler)

        cls._scheduler.start()
        logger.info("✅ Scheduler iniciado correctamente")
        logger.info("📅 Tareas programadas:")
        logger.info("  - Alertas: Diario a las 2:00 AM")
        logger.info("  - Backups: Diario a las 3:00 AM")
        logger.info("  - Reset canales: Diario a las 4:00 AM")
        logger.info("  - Limpieza invitados: Diario a las 4:30 AM")
    
    @classmethod
    def _programar_camaras(cls, scheduler):
        """Tareas de las cámaras. Si coinciden, esperan unas a otras."""
        for funcion, trigger, id, nombre, margen in (
            (cls._job_archivar_camaras, IntervalTrigger(seconds=20), 'camaras_archivar', 'Archivado de imágenes de las cámaras', 20),
            (cls._job_recoger_camaras, CronTrigger(minute='*'), 'camaras_recoger', 'Recogida por URL de las cámaras', 30),
            (cls._job_espacio_camaras, CronTrigger(minute=15), 'camaras_espacio', 'Control del espacio de las cámaras', 1800),
            (cls._job_limpiar_camaras, CronTrigger(hour=0, minute=30), 'camaras_limpieza', 'Limpieza diaria de las cámaras', 3600),
            # Menos de una hora, para que con lo que tarda en crearse no llegue a llevar más de una hora de retraso
            (cls._job_animacion_dia, IntervalTrigger(minutes=50, start_date=datetime.now(timezone.utc) + timedelta(minutes=1)),
             'camaras_animacion_dia', 'Animación del último día de las cámaras', 1800),
        ):
            scheduler.add_job(func=funcion, trigger=trigger, id=id, name=nombre, replace_existing=True,
                              max_instances=1, coalesce=True, misfire_grace_time=margen)
        # Anota cada ejecución: con una cada 20 segundos taparía el resto. Los fallos se siguen registrando
        logging.getLogger("apscheduler.executors.default").setLevel(logging.WARNING)
        logger.info("  - Cámaras: archivado cada 20 s, espacio cada hora y limpieza%s a las 00:30",
                    " EN SIMULACIÓN" if settings.camaras_limpieza_simulada else "")

    @classmethod
    def _job_archivar_camaras(cls):
        from app.services import camaras_service
        cls._con_sesion("archivar las imágenes de las cámaras", camaras_service.archivar)

    @classmethod
    def _job_recoger_camaras(cls):
        from app.services import recogida_service
        cls._con_sesion("recoger las imágenes de las cámaras", recogida_service.recoger)

    @classmethod
    def _job_espacio_camaras(cls):
        from app.services import camaras_service
        cls._con_sesion("controlar el espacio de las cámaras", camaras_service.controlar_espacio)

    @classmethod
    def _job_limpiar_camaras(cls):
        from app.services import camaras_service
        cls._con_sesion("limpiar las imágenes de las cámaras", camaras_service.limpiar)
        from app.services import animaciones_service
        cls._con_sesion("crear las animaciones del mes y del año", animaciones_service.actualizar_mes_y_anio)

    @classmethod
    def _job_animacion_dia(cls):
        from app.services import animaciones_service
        cls._con_sesion("crear la animación del día", animaciones_service.actualizar_dia)

    @staticmethod
    def _con_sesion(tarea: str, funcion):
        with SessionLocal() as db:
            try:
                funcion(db)
            except Exception:
                logger.exception("Error al %s", tarea)

    @classmethod
    def shutdown(cls):
        """Detener el scheduler"""
        if cls._scheduler is not None:
            cls._scheduler.shutdown()
            cls._scheduler = None
            logger.info("🛑 Scheduler detenido")
    
    @classmethod
    def _job_generar_alertas(cls):
        """
        Job: Generar alertas de documentación para todos los clubes
        Se ejecuta diariamente a las 2:00 AM
        """
        logger.info("🔔 Iniciando generación automática de alertas...")
        
        db = SessionLocal()
        try:
            # Obtener todos los clubes con alertas habilitadas
            clubes = db.query(Club).filter(
                Club.alertas_documentacion_enabled == True
            ).all()
            
            if not clubes:
                logger.info("No hay clubes con alertas habilitadas")
                return
            
            total_creadas = 0
            total_actualizadas = 0
            total_resueltas = 0
            
            for club in clubes:
                try:
                    stats = AlertaService.generar_alertas_documentacion_club(db, club.id)
                    total_creadas += stats.get('creadas', 0)
                    total_actualizadas += stats.get('actualizadas', 0)
                    total_resueltas += stats.get('resueltas', 0)
                    logger.debug(f"  Club '{club.nombre}': {stats}")
                except Exception as e:
                    logger.error(f"Error al generar alertas para club {club.id}: {e}")
            
            logger.info(
                f"✅ Alertas generadas - "
                f"Creadas: {total_creadas}, "
                f"Actualizadas: {total_actualizadas}, "
                f"Resueltas: {total_resueltas}"
            )
            
        except Exception as e:
            logger.error(f"❌ Error en job de generación de alertas: {e}")
        finally:
            db.close()
    
    @classmethod
    def _job_backups_automaticos(cls):
        """
        Job: Crear backups automáticos según configuración
        Se ejecuta diariamente a las 3:00 AM
        """
        logger.info("💾 Iniciando verificación de backups automáticos...")
        
        db = SessionLocal()
        try:
            # Obtener configuración de backups
            config = db.query(SystemConfig).first()
            
            if not config or not config.backup_automatico_habilitado:
                logger.info("Backups automáticos deshabilitados")
                return
            
            # Verificar si es momento de hacer backup
            ahora = datetime.utcnow()
            
            if config.backup_ultimo_ejecutado:
                dias_desde_ultimo = (ahora - config.backup_ultimo_ejecutado).days
                
                if dias_desde_ultimo < config.backup_frecuencia_dias:
                    logger.info(
                        f"No es necesario hacer backup. "
                        f"Último: {config.backup_ultimo_ejecutado.strftime('%Y-%m-%d')}, "
                        f"Frecuencia: cada {config.backup_frecuencia_dias} días"
                    )
                    return
            
            # Crear backup (export lógico JSON, agnóstico al motor)
            logger.info("Creando backup automático...")
            from app.services import data_transfer

            backup_path = data_transfer.create_backup_file(db)
            file_size_mb = backup_path.stat().st_size / (1024 * 1024)

            logger.info(f"✅ Backup creado: {backup_path.name} ({file_size_mb:.2f} MB)")
            
            # Actualizar fecha de último backup
            config.backup_ultimo_ejecutado = ahora
            db.commit()
            
            # Limpiar backups antiguos
            cls._cleanup_old_backups(config.backup_max_archivos)
            
        except Exception as e:
            logger.error(f"❌ Error en job de backups automáticos: {e}")
            db.rollback()
        finally:
            db.close()
    
    @classmethod
    def _job_reset_canales(cls):
        """
        Job: Reset diario de canales de vuelo
        Se ejecuta diariamente a las 4:00 AM
        Elimina todas las ocupaciones y estados de vuelo.
        """
        logger.info("📡 Iniciando reset diario de canales...")

        db = SessionLocal()
        try:
            from app.services.canal_service import CanalService
            count = CanalService.reset_todos_los_clubes(db)
            logger.info(f"✅ Reset de canales completado: {count} ocupaciones eliminadas")
        except Exception as e:
            logger.error(f"❌ Error en job de reset de canales: {e}")
            db.rollback()
        finally:
            db.close()

    @classmethod
    def _job_limpiar_invitados(cls):
        """
        Job: Limpieza de sesiones de invitados inactivas
        Se ejecuta diariamente a las 4:30 AM
        Elimina sesiones con más de 24h sin actividad.
        """
        logger.info("🐷 Iniciando limpieza de sesiones de invitados...")

        db = SessionLocal()
        try:
            from app.services.invitado_service import InvitadoService
            count = InvitadoService.limpiar_sesiones_inactivas(db, horas=24)
            logger.info(f"✅ Limpieza de invitados completada: {count} sesiones eliminadas")
        except Exception as e:
            logger.error(f"❌ Error en job de limpieza de invitados: {e}")
            db.rollback()
        finally:
            db.close()
    
    @staticmethod
    def _cleanup_old_backups(max_archivos: int):
        """Eliminar backups antiguos manteniendo solo los últimos N"""
        try:
            from app.services import data_transfer
            eliminados = data_transfer.cleanup_old_backups(max_archivos)
            if eliminados:
                logger.info(f"Limpieza completada. Eliminados: {eliminados} backups antiguos")
        except Exception as e:
            logger.error(f"Error al limpiar backups antiguos: {e}")
    
    @classmethod
    def get_status(cls) -> dict:
        """Obtener estado del scheduler"""
        if cls._scheduler is None:
            return {
                "running": False,
                "jobs": []
            }
        
        jobs = []
        for job in cls._scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
                "trigger": str(job.trigger)
            })
        
        return {
            "running": cls._scheduler.running,
            "jobs": jobs
        }
