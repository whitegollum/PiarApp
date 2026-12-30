"""Animaciones de las cámaras y el endpoint que da sus imágenes."""
import io
import os
import re
import shutil
import subprocess
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from PIL import Image

from app.config import settings
from app.database.db import engine
from app.services import animaciones_service as an
from app.services import camaras_config_service as cfg
from app.services import camaras_service as cs
from app.services.scheduler_service import SchedulerService
from tests.ayudas import cabeceras, crear_club, crear_usuario, unir

UTC = timezone.utc
MADRID = ZoneInfo("Europe/Madrid")
AHORA = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
HOY = date(2026, 12, 30)

# En la integración continua tiene que estar: allí no se saltan
con_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg") and not os.environ.get("CI"), reason="Falta ffmpeg")


def jpeg(ancho=320, alto=240, modo="RGB", **opciones) -> bytes:
    datos = io.BytesIO()
    Image.effect_noise((ancho, alto), 40).convert(modo).save(datos, "JPEG", **opciones)
    return datos.getvalue()


@pytest.fixture
def raiz(tmp_path, monkeypatch) -> Path:
    monkeypatch.setattr(settings, "camaras_dir", str(tmp_path))
    return tmp_path


@pytest.fixture
def club(db):
    club = crear_club(db, "ranchito", crear_usuario(db, "admin"))
    return club


@pytest.fixture
def camara(db, raiz, club):
    return cfg.dar_de_alta(db, 1, "ranchito", "Pista")


@pytest.fixture
def socio(db, club):
    socio = crear_usuario(db, "socio")
    unir(db, socio, club)
    return socio


def archivada(instante, datos=None, numero=1) -> Path:
    ruta = cs.ruta_archivo(numero, instante)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(datos or jpeg())
    return ruta


@pytest.fixture
def creados(monkeypatch):
    """Sin ffmpeg: anota lo que se pediría y deja un archivo."""
    pedidos = []

    def crear(imagenes, destino, por_segundo):
        pedidos.append((destino.stem, len(imagenes), por_segundo))
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"video")

    monkeypatch.setattr(an, "crear_video", crear)
    return pedidos


# ==================== QUÉ IMÁGENES ====================

def cada_minuto(dias):
    return [AHORA - timedelta(minutes=m) for m in range(dias * 1440)]


def test_que_imagenes_lleva_cada_animacion():
    """CAM-31: el mes y el año llevan cinco al día, también en los días que conservan más."""
    imagenes = cada_minuto(400)
    dia = an.elegir("dia", imagenes, AHORA, MADRID)
    assert len(dia) == 1441 and dia[0] == AHORA - timedelta(days=1) and dia[-1] == AHORA
    for vista, dias in (("mes", 30), ("anio", 365)):
        elegidas = an.elegir(vista, imagenes, AHORA, MADRID)
        assert elegidas == sorted(elegidas)
        por_dia = {}
        for i in elegidas:
            por_dia.setdefault((HOY - i.astimezone(MADRID).date()).days, []).append(i)
        assert por_dia.pop(0)  # Hoy, lo que haya hasta ahora
        assert {d: len(v) for d, v in por_dia.items()} == {d: 5 for d in range(1, dias + 1)}


def test_la_limpieza_no_cambia_el_mes_ni_el_ano():
    imagenes = cada_minuto(60)
    quedan = cs.conservar(imagenes, HOY, MADRID)
    for vista in ("mes", "anio"):
        assert an.elegir(vista, imagenes, AHORA, MADRID) == an.elegir(vista, quedan, AHORA, MADRID)


# ==================== CUÁNDO SE REHACEN ====================

def test_la_del_dia_solo_si_hay_imagenes_nuevas(db, camara, creados):
    """CAM-32."""
    archivada(AHORA - timedelta(minutes=5), b"x")
    assert an.actualizar(db, ["dia"], AHORA) == 1
    assert an.actualizar(db, ["dia"], AHORA) == 0
    archivada(AHORA - timedelta(minutes=1), b"x")
    assert an.actualizar(db, ["dia"], AHORA) == 1
    assert creados == [("dia", 1, 24), ("dia", 2, 24)]
    assert an.ruta(1, "dia").stat().st_mtime == (AHORA - timedelta(minutes=1)).timestamp()


def test_si_el_ultimo_dia_no_hay_nada_se_retira(db, camara, creados):
    """CAM-33: una animación vieja no puede pasar por la de las últimas 24 horas."""
    archivada(datetime(2026, 12, 30, 9, 0, tzinfo=UTC), b"x")
    an.actualizar(db, an.VISTAS, AHORA)
    assert all(an.ruta(1, v).exists() for v in an.VISTAS)
    an.actualizar(db, an.VISTAS, AHORA + timedelta(days=2))
    assert [v for v in an.VISTAS if an.ruta(1, v).exists()] == ["mes", "anio"]


def test_desactivada_no_se_anima(db, camara, creados):
    archivada(AHORA, b"x")
    camara.origen = "desactivada"
    db.commit()
    assert an.actualizar(db, an.VISTAS, AHORA) == 0


def test_un_fallo_no_para_a_las_demas_ni_quita_la_anterior(db, camara, monkeypatch, caplog):
    cfg.dar_de_alta(db, 2, "ranchito", "Cielo")
    for n in (1, 2):
        archivada(AHORA, b"x", numero=n)
    an.ruta(1, "dia").parent.mkdir(parents=True)
    an.ruta(1, "dia").write_bytes(b"anterior")
    os.utime(an.ruta(1, "dia"), (0, 0))

    def crear(imagenes, destino, por_segundo):
        if destino.parent.name == "1":
            raise an.ErrorAnimacion("no sale")
        destino.parent.mkdir(parents=True)
        destino.write_bytes(b"video")

    monkeypatch.setattr(an, "crear_video", crear)
    assert an.actualizar(db, ["dia"], AHORA) == 1
    assert an.ruta(1, "dia").read_bytes() == b"anterior"
    assert "Cámara 1: no se ha podido crear" in caplog.text


def test_crear_un_video_no_frena_el_archivado(db, camara, monkeypatch):
    """CAM-10: tardan minutos y el archivado va cada 20 segundos."""
    archivada(AHORA, b"x")
    libre = []
    monkeypatch.setattr(an, "crear_video", lambda *_: libre.append(not cs._uno_a_la_vez.locked()) or an.ruta(1, "dia").touch())
    an.ruta(1, "dia").parent.mkdir(parents=True)
    an.actualizar(db, ["dia"], AHORA)
    assert libre == [True]


def test_mes_y_ano_se_hacen_despues_de_la_limpieza(monkeypatch):
    orden = []
    monkeypatch.setattr(cs, "limpiar", lambda db: orden.append("limpieza"))
    monkeypatch.setattr(an, "actualizar_mes_y_anio", lambda db: orden.append("animaciones"))
    SchedulerService._job_limpiar_camaras()
    assert orden == ["limpieza", "animaciones"]


def test_un_club_nuevo_no_hereda_las_animaciones(db, raiz, club):
    an.ruta(1, "anio").parent.mkdir(parents=True)
    an.ruta(1, "anio").write_bytes(b"de otro club")
    cfg.dar_de_alta(db, 1, "ranchito", "Pista")
    assert not an.ruta(1, "anio").exists()


# ==================== EL VÍDEO ====================

def analizar(video: Path) -> str:
    """Lo decodifica entero. Devuelve lo que cuenta ffmpeg."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-f", "null", "-"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stderr


@con_ffmpeg
def test_crea_un_mp4_con_todas_las_imagenes(raiz):
    """También si la cámara cambia de resolución, si alguna es gris o si lleva miniatura dentro."""
    exif = Image.Exif()
    exif[0x010E] = "x" * 2000
    variadas = [jpeg(2560, 1440), jpeg(640, 480), jpeg(320, 240, "L"), jpeg(exif=exif.tobytes()),
                jpeg(progressive=True), jpeg(1280, 720)]
    imagenes = [archivada(AHORA + timedelta(minutes=i), d) for i, d in enumerate(variadas * 4)]
    destino = raiz / "animaciones" / "1" / "dia.mp4"
    an.crear_video(imagenes, destino, 12)
    informe = analizar(destino)
    assert "Video: h264" in informe and "yuv420p" in informe and "1280x720" in informe
    assert "Audio" not in informe
    assert re.findall(r"frame=\s*(\d+)", informe)[-1] == "24"
    assert "Duration: 00:00:02.00" in informe
    assert [p.name for p in destino.parent.iterdir()] == ["dia.mp4"]


@con_ffmpeg
def test_se_salta_las_que_borre_la_limpieza_mientras_tanto(raiz):
    imagenes = [archivada(AHORA + timedelta(minutes=i)) for i in range(5)]
    imagenes[1].unlink()
    an.crear_video(imagenes, raiz / "v.mp4", 12)
    assert re.findall(r"frame=\s*(\d+)", analizar(raiz / "v.mp4"))[-1] == "4"


@con_ffmpeg
def test_si_ffmpeg_falla_queda_la_anterior(raiz):
    destino = raiz / "dia.mp4"
    destino.write_bytes(b"anterior")
    buena = archivada(AHORA)
    mala = archivada(AHORA - timedelta(minutes=1), b"no es una imagen" * 100_000)
    with pytest.raises(an.ErrorAnimacion, match="ffmpeg"):
        # Solo la última tiene que ser legible para calcular el tamaño, y desaparece antes de enviarse
        original = an._enviar
        try:
            an._enviar = lambda imagenes, proceso: original([mala], proceso)
            an.crear_video([mala, buena], destino, 12)
        finally:
            an._enviar = original
    assert destino.read_bytes() == b"anterior"
    assert not destino.with_suffix(".tmp").exists()


@con_ffmpeg
def test_un_video_que_no_termina_se_corta(raiz, monkeypatch):
    import time
    monkeypatch.setattr(an, "TIEMPO_LIMITE", 0.2)
    monkeypatch.setattr(an, "_enviar", lambda imagenes, proceso: time.sleep(1))
    with pytest.raises(an.ErrorAnimacion):
        an.crear_video([archivada(AHORA)], raiz / "dia.mp4", 12)
    assert not (raiz / "dia.mp4").exists()


@con_ffmpeg
def test_un_video_a_medias_no_sustituye_al_anterior(raiz, monkeypatch):
    import time
    destino = raiz / "dia.mp4"
    destino.write_bytes(b"anterior")
    escrito = []

    def cortar(imagenes, proceso):
        for _ in range(100):
            proceso.stdin.write(imagenes[0].read_bytes())
        proceso.stdin.flush()
        time.sleep(1)
        proceso.kill()
        proceso.wait()
        escrito.append(destino.with_suffix(".tmp").stat().st_size)

    monkeypatch.setattr(an, "_enviar", cortar)
    with pytest.raises(an.ErrorAnimacion):
        an.crear_video([archivada(AHORA)], destino, 12)
    assert escrito[0] > 0
    assert destino.read_bytes() == b"anterior"


def test_sin_ffmpeg_lo_explica(raiz, monkeypatch):
    monkeypatch.setattr(an.shutil, "which", lambda _: None)
    with pytest.raises(an.ErrorAnimacion, match="no está instalado"):
        an.crear_video([archivada(AHORA)], raiz / "dia.mp4", 12)


# ==================== ENDPOINT ====================

def pedir(client, club, usuario, vista=None, numero=1):
    return client.get(f"/api/clubes/{club.id}/camaras/{numero}/imagen", params={"vista": vista} if vista else {},
                      headers=cabeceras(usuario) if usuario else {})


def test_la_mas_reciente_con_su_hora(client, db, club, camara, socio):
    """CAM-25, CAM-30."""
    camara.ultima_imagen_en = AHORA + timedelta(seconds=42)
    db.commit()
    datos = jpeg()
    archivada(AHORA, datos)
    r = pedir(client, club, socio)
    assert r.status_code == 200 and r.content == datos
    assert r.headers["content-type"] == "image/jpeg"
    assert parsedate_to_datetime(r.headers["last-modified"]) == AHORA + timedelta(seconds=42)
    assert r.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("vista", an.VISTAS)
def test_cada_animacion(client, db, club, camara, socio, creados, vista):
    """CAM-30, CAM-32: pedirla no la crea."""
    imagen = datetime(2026, 12, 30, 9, 0, tzinfo=UTC)
    archivada(imagen, b"x")
    r = pedir(client, club, socio, vista)
    assert r.status_code == 404 and "Todavía no hay imágenes" in r.json()["detail"]
    assert creados == []
    an.actualizar(db, [vista], AHORA)
    r = pedir(client, club, socio, vista)
    assert (r.status_code, r.content, r.headers["content-type"]) == (200, b"video", "video/mp4")
    assert parsedate_to_datetime(r.headers["last-modified"]) == imagen
    assert r.headers["cache-control"] == "private, no-store"  # VIS-20: otra cuenta del mismo navegador no lo hereda


def test_quien_puede_verlas(client, db, club, camara, socio):
    """CAM-23."""
    archivada(AHORA)
    ajeno, suspendido = crear_usuario(db, "ajeno"), crear_usuario(db, "suspendido")
    unir(db, suspendido, club, estado="suspendido")
    otro = crear_club(db, "otro", ajeno)
    unir(db, ajeno, otro, "administrador")
    for vista in (None, *an.VISTAS):
        assert pedir(client, club, None, vista).status_code == 401
        assert pedir(client, club, ajeno, vista).status_code == 403
        assert pedir(client, club, suspendido, vista).status_code == 403
        # Desde su club tampoco llega a la cámara de otro
        assert pedir(client, otro, ajeno, vista).status_code == 404
    assert pedir(client, club, socio).status_code == 200
    assert pedir(client, club, crear_usuario(db, "super", es_superadmin=True)).status_code == 200


def test_lo_que_no_se_puede_pedir(client, db, club, camara, socio):
    """CAM-33."""
    r = pedir(client, club, socio)
    assert r.status_code == 404 and "todavía no ha enviado" in r.json()["detail"]
    archivada(AHORA)
    assert pedir(client, club, socio, numero=2).status_code == 404
    assert pedir(client, club, socio, numero=3).status_code == 422
    assert pedir(client, club, socio, numero="..").status_code in (404, 422)
    assert pedir(client, club, socio, vista="../dia").status_code == 422
    camara.origen = "desactivada"
    db.commit()
    assert pedir(client, club, socio).status_code == 404


def test_sin_configurar_no_falla(client, club, camara, socio, monkeypatch):
    """CAM-28."""
    monkeypatch.setattr(settings, "camaras_dir", "")
    assert {pedir(client, club, socio, v).status_code for v in (None, *an.VISTAS)} == {404}


def test_la_descarga_no_retiene_la_base_de_datos(client, club, camara, socio, monkeypatch):
    """Con móviles lentos descargando vídeos se agotarían las conexiones."""
    from app.routes import camaras as rutas
    archivada(AHORA)
    abiertas = []

    class Respuesta(rutas.FileResponse):
        async def __call__(self, *a):
            abiertas.append(engine.pool.checkedout())
            await super().__call__(*a)

    if not hasattr(engine.pool, "checkedout"):
        pytest.skip("Este motor no reserva conexiones")
    monkeypatch.setattr(rutas, "FileResponse", Respuesta)
    url, permiso = f"/api/clubes/{club.id}/camaras/1/imagen", cabeceras(socio)
    antes = engine.pool.checkedout()  # La que tiene abierta la propia prueba
    assert client.get(url, headers=permiso).status_code == 200
    assert abiertas == [antes]


def test_el_contrato_declara_los_dos_tipos(client):
    r = client.get("/openapi.json").json()["paths"]["/api/clubes/{club_id}/camaras/{numero}/imagen"]["get"]
    assert set(r["responses"]["200"]["content"]) == {"image/jpeg", "video/mp4"}
