"""Archivo de las cámaras: comprobación, orden, limpieza y espacio."""
import io
import json
import logging
import random
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from PIL import Image
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.models.camara import Camara
from app.services import camaras_config_service as cfg
from app.services import camaras_service as cs
from app.services import data_transfer
from app.services.email_service import EmailService, ErrorEmail
from app.services.scheduler_service import SchedulerService
from app.utils.errores import ReglaIncumplida
from scripts import camaras as orden
from tests.ayudas import crear_club, crear_usuario

UTC = timezone.utc
MADRID = ZoneInfo("Europe/Madrid")
AHORA = datetime(2026, 12, 30, 23, 30, tzinfo=UTC)  # 00:30 del 31 en Madrid


def jpeg(ancho=320, alto=240, formato="JPEG") -> bytes:
    datos = io.BytesIO()
    Image.effect_noise((ancho, alto), 40).convert("RGB").save(datos, formato)
    return datos.getvalue()


JPEG = jpeg()


@pytest.fixture
def raiz(tmp_path, monkeypatch) -> Path:
    monkeypatch.setattr(settings, "camaras_dir", str(tmp_path))
    for n in cs.NUMEROS:
        (tmp_path / "entrada" / str(n)).mkdir(parents=True)
    return tmp_path


@pytest.fixture
def club(db):
    return crear_club(db, "ranchito", crear_usuario(db, "admin", es_superadmin=True))


@pytest.fixture
def camara(db, raiz, club) -> Camara:
    return cfg.dar_de_alta(db, 1, "ranchito", "Pista")


def llega(raiz, instante, datos=JPEG, numero=1, nombre=None) -> Path:
    ruta = raiz / "entrada" / str(numero) / (nombre or f"{instante:%Y%m%dT%H%M%S%f}Z-{random.randrange(16**8):08x}.jpg")
    ruta.write_bytes(datos)
    return ruta


def recogida(raiz, instante, datos=JPEG, numero=1) -> Path:
    ruta = raiz / "recogida" / str(numero) / f"{instante:%Y%m%dT%H%M%S%f}Z-00000000.jpg"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(datos)
    return ruta


def archivada(raiz, instante, datos=b"x", numero=1) -> Path:
    ruta = cs.ruta_archivo(numero, instante)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(datos)
    return ruta


def archivos(raiz, carpeta="archivo") -> list[str]:
    base = raiz / carpeta
    return sorted(p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file())


# ==================== ARCHIVADO ====================

def test_archiva_por_camara_y_fecha_en_utc(db, raiz, camara):
    """CAM-7, CAM-8."""
    llega(raiz, datetime(2026, 12, 30, 23, 59, 58, tzinfo=UTC))
    assert cs.archivar(db) == 1
    assert archivos(raiz) == ["1/2026/12/30/2359.jpg"]
    assert cs.ruta_archivo(1, AHORA).parent.joinpath("2359.jpg").read_bytes() == JPEG
    assert archivos(raiz, "entrada") == []


def test_una_por_minuto_y_se_queda_la_primera(db, raiz, camara):
    """CAM-6, también si la segunda llega en otra pasada."""
    minuto = datetime(2026, 12, 30, 10, 5, tzinfo=UTC)
    primera, otra = jpeg(100, 100), jpeg(50, 50)
    llega(raiz, minuto + timedelta(seconds=40), otra)
    llega(raiz, minuto + timedelta(seconds=2), primera)
    assert cs.archivar(db) == 1
    llega(raiz, minuto + timedelta(seconds=59), otra)
    assert cs.archivar(db) == 0
    assert archivos(raiz) == ["1/2026/12/30/1005.jpg"]
    assert (raiz / "archivo/1/2026/12/30/1005.jpg").read_bytes() == primera
    assert archivos(raiz, "entrada") == []


@pytest.mark.parametrize("datos", [
    JPEG[:len(JPEG) // 2], b"", b"<html>hola</html>", jpeg(formato="PNG"), JPEG[:200],
    JPEG + b"\0" * cs.MAX_BYTES,
], ids=["cortada", "vacía", "html", "png", "solo la cabecera", "más de 5 MB"])
def test_lo_que_no_es_un_jpeg_completo_se_elimina_y_se_registra(db, raiz, camara, datos, caplog):
    """CAM-4, CAM-18: por el contenido, no por la extensión."""
    llega(raiz, AHORA, datos)
    llega(raiz, AHORA + timedelta(minutes=1))
    assert cs.archivar(db) == 1
    assert archivos(raiz) == ["1/2026/12/30/2331.jpg"]
    assert archivos(raiz, "entrada") == []
    assert "imagen descartada" in caplog.text


def test_demasiados_pixeles(monkeypatch):
    monkeypatch.setattr(cs, "MAX_PIXELES", 100)
    with pytest.raises(cs.ImagenNoValida, match="píxeles"):
        cs.comprobar_imagen(JPEG)


def test_no_toca_las_subidas_a_medias(db, raiz, camara):
    """CAM-4: el servidor FTP las llama .parcial hasta que terminan."""
    llega(raiz, AHORA, nombre="20261230T233000000000Z-00000000.parcial")
    assert cs.archivar(db) == 0
    assert len(archivos(raiz, "entrada")) == 1


def test_un_nombre_ajeno_no_acaba_en_el_archivo(db, raiz, camara):
    llega(raiz, AHORA, nombre="foto.jpg")
    llega(raiz, AHORA, nombre="20269930T233000000000Z-00000000.jpg")
    assert cs.archivar(db) == 0
    assert archivos(raiz) == archivos(raiz, "entrada") == []


def test_al_volver_procesa_lo_pendiente_con_su_hora(db, raiz, camara):
    """CAM-5, CAM-11: los minutos sin imagen quedan como huecos."""
    for minuto in (0, 1, 5):
        llega(raiz, datetime(2026, 12, 1, 8, minuto, tzinfo=UTC))
    assert cs.archivar(db) == 3
    assert [r[-8:] for r in archivos(raiz)] == ["0800.jpg", "0801.jpg", "0805.jpg"]


def test_sin_ficha_espera_y_desactivada_se_descarta(db, raiz, camara):
    """ORI-3, ORI-7. Lo que espera sin ficha se archiva al darla de alta."""
    camara.origen = "desactivada"
    db.commit()
    llega(raiz, AHORA, numero=1)
    recogida(raiz, AHORA)
    esperando = llega(raiz, AHORA, numero=2)
    assert cs.archivar(db) == 0
    assert archivos(raiz) == archivos(raiz, "recogida") == []
    assert archivos(raiz, "entrada") == [f"2/{esperando.name}"]
    cfg.dar_de_alta(db, 2, "ranchito", "Cielo")
    assert cs.archivar(db) == 1


@pytest.mark.parametrize("origen, queda", [("ftp", "ftp"), ("http", "http"), ("desactivada", None)])
def test_solo_se_archiva_el_origen_elegido(db, raiz, camara, origen, queda):
    """ORI-1, ORI-3: en minutos distintos y en el mismo."""
    fotos = {"ftp": jpeg(100, 100), "http": jpeg(50, 50)}
    camara.url_recogida, camara.origen = "cifrada", origen
    db.commit()
    for minuto in (0, 1):
        llega(raiz, AHORA + timedelta(minutes=minuto), fotos["ftp"])
    for minuto in (1, 2):
        recogida(raiz, AHORA + timedelta(minutes=minuto), fotos["http"])
    assert cs.archivar(db) == (2 if queda else 0)
    guardadas = [(raiz / "archivo" / r).read_bytes() for r in archivos(raiz)]
    assert guardadas == ([fotos[queda]] * 2 if queda else [])
    assert archivos(raiz, "entrada") == archivos(raiz, "recogida") == []


def test_lo_que_aun_esta_llegando_no_se_toca(db, raiz, camara):
    camara.origen = "desactivada"
    db.commit()
    a_medias = llega(raiz, AHORA, nombre="20261230T233000000000Z-00000000.parcial")
    cs.archivar(db)
    assert a_medias.exists()


def test_cambiar_de_origen_no_borra_lo_guardado(db, raiz, camara):
    """ORI-8, y sigue pasando por la limpieza."""
    vieja = AHORA - timedelta(days=5)
    for m in range(3):
        archivada(raiz, vieja + timedelta(minutes=m))
    camara.url_recogida = "cifrada"
    for origen in ("http", "desactivada", "ftp"):
        camara.origen = origen
        db.commit()
        cs.archivar(db)
        assert len(archivos(raiz)) == 3
    camara.origen = "desactivada"
    db.commit()
    assert cs.limpiar(db, AHORA, simular=False)[0].borradas == 2


def test_descartar_se_avisa_una_vez_por_cambio(db, raiz, camara, caplog):
    aviso = "su origen es «desactivada» y llegan fotos a entrada"
    camara.origen = "desactivada"
    db.commit()
    for minuto in range(3):
        llega(raiz, AHORA + timedelta(minutes=minuto))
        cs.archivar(db)
    assert caplog.text.count(aviso) == 1
    for origen in ("ftp", "desactivada"):
        camara.origen = origen
        db.commit()
        llega(raiz, AHORA)
        cs.archivar(db)
    assert caplog.text.count(aviso) == 2


def test_si_no_se_puede_descartar_se_sigue_archivando(db, raiz, camara, monkeypatch, caplog):
    llega(raiz, AHORA)
    recogida(raiz, AHORA)
    borrar = Path.unlink

    def falla(ruta, *a, **k):
        if "recogida" in ruta.parts:
            raise PermissionError("disco")
        borrar(ruta, *a, **k)

    monkeypatch.setattr(Path, "unlink", falla)
    assert cs.archivar(db) == 1
    assert "no se puede borrar lo que se descarta" in caplog.text


@pytest.mark.parametrize("cambio", [{"origen": "otro"}, {"origen": "http", "url_recogida": None}])
def test_la_base_de_datos_no_admite_un_origen_imposible(db, camara, cambio):
    """ORI-1, ORI-4."""
    with pytest.raises(IntegrityError):
        db.query(Camara).update(cambio)
    db.rollback()


def test_un_fallo_del_disco_no_pierde_imagenes_ni_para_a_la_otra(db, raiz, camara, monkeypatch, caplog):
    cfg.dar_de_alta(db, 2, "ranchito", "Cielo")
    llega(raiz, AHORA, numero=1)
    llega(raiz, AHORA, numero=2)
    mover = cs.os.replace

    def falla_la_1(origen, destino):
        if "archivo/1/" in Path(destino).as_posix():
            raise PermissionError("disco")
        mover(origen, destino)

    monkeypatch.setattr(cs.os, "replace", falla_la_1)
    assert cs.archivar(db) == 1
    assert archivos(raiz) == ["2/2026/12/30/2330.jpg"]
    assert [a[:2] for a in archivos(raiz, "entrada")] == ["1/"]
    assert "Cámara 1: no se puede archivar" in caplog.text


def test_ultima_imagen(db, raiz, camara):
    """CAM-9."""
    assert cs.ultima_imagen(camara) is None
    llega(raiz, AHORA)
    cs.archivar(db)
    llega(raiz, AHORA - timedelta(days=2))  # Una atrasada no pasa a ser la última
    cs.archivar(db)
    db.refresh(camara)
    assert camara.ultima_imagen_en.replace(tzinfo=UTC) == AHORA
    assert cs.ultima_imagen(camara) == (cs.ruta_archivo(1, AHORA), AHORA)


def test_ultima_imagen_si_la_limpieza_borro_la_mas_reciente(db, raiz, camara):
    """Una cámara parada hace días: queda la primera de su última hora."""
    parada = AHORA - timedelta(days=4)
    for minutos in (-90, -20, 0):
        llega(raiz, parada + timedelta(minutes=minutos))
    cs.archivar(db)
    cs.limpiar(db, AHORA, simular=False)
    db.refresh(camara)
    assert not cs.ruta_archivo(1, parada).exists()
    queda = parada - timedelta(minutes=20)
    assert cs.ultima_imagen(camara) == (cs.ruta_archivo(1, queda), queda)


# ==================== LIMPIEZA ====================

def cada_minuto(desde: datetime, hasta: datetime) -> list[datetime]:
    return [desde + timedelta(minutes=m) for m in range(int((hasta - desde).total_seconds() // 60))]


HOY = date(2026, 12, 31)


@pytest.fixture(scope="module")
def trece_meses():
    return cada_minuto(datetime(2025, 12, 1, tzinfo=UTC), AHORA)


def test_un_ano_deja_lo_de_cada_tramo(trece_meses):
    """CAM-12, CAM-15."""
    quedan = cs.conservar(trece_meses, HOY, MADRID)
    por_antiguedad = Counter((HOY - i.astimezone(MADRID).date()).days for i in quedan)
    assert por_antiguedad.pop(0) == 30
    assert por_antiguedad.pop(1) == 1440
    assert {por_antiguedad.pop(d) for d in range(2, 9)} == {24}
    assert por_antiguedad == {d: 5 for d in range(9, 366)}
    antiguas = [i.astimezone(MADRID) for i in quedan if (HOY - i.astimezone(MADRID).date()).days > 8]
    assert {f"{i:%H:%M}" for i in antiguas} == {"09:00", "11:00", "13:00", "15:00", "17:00"}


def test_no_depende_de_cuando_se_ejecuta(trece_meses):
    """CAM-13: a diario, cada varios días o repetida, con huecos y cambios de hora."""
    azar = random.Random(1)
    con_huecos = [i for i in trece_meses if azar.random() > .4 and not (i.hour in (8, 9) and i.day % 7 == 0)]
    de_una_vez = cs.conservar(con_huecos, HOY, MADRID)
    assert cs.conservar(de_una_vez, HOY, MADRID) == de_una_vez
    por_dia = {}
    for i in con_huecos:
        por_dia.setdefault(i.astimezone(MADRID).date(), []).append(i)
    for cada in (1, 10):
        actual, dia = set(), date(2025, 12, 1)
        while dia <= HOY:
            actual.update(por_dia.get(dia, ()))
            if dia == HOY or dia.toordinal() % cada == 0:
                actual = cs.conservar(actual, dia, MADRID)
            dia += timedelta(days=1)
        assert actual == de_una_vez


@pytest.mark.parametrize("dia, horas", [(date(2026, 3, 29), 23), (date(2026, 10, 25), 25)])
def test_cambios_de_hora(trece_meses, dia, horas):
    del_dia = [i for i in trece_meses if i.astimezone(MADRID).date() == dia]
    assert len(cs.conservar(del_dia, dia + timedelta(days=3), MADRID)) == horas
    assert sorted(i.astimezone(MADRID).hour for i in cs.las_del_dia(del_dia, dia, MADRID)) == [9, 11, 13, 15, 17]


@pytest.mark.parametrize("hay, quedan", [
    (["08:10", "09:50"], ["09:50"]),            # la más próxima, dentro del margen
    (["08:00", "10:00"], ["10:00"]),            # a la misma distancia, la posterior
    (["07:59", "10:01"], ["10:01"]),            # a más de una hora de las 9; las 10:01 valen para las 11
    (["10:00"], ["10:00"]),                     # la misma puede servir a dos horas
    (["03:00", "22:00"], []),                   # si no hay ninguna cerca, el hueco
])
def test_si_falta_la_de_su_hora(hay, quedan):
    """CAM-15."""
    dia = date(2026, 7, 1)
    instantes = [datetime.fromisoformat(f"{dia}T{h}").replace(tzinfo=MADRID).astimezone(UTC) for h in hay]
    assert sorted(f"{i.astimezone(MADRID):%H:%M}" for i in cs.las_del_dia(instantes, dia, MADRID)) == quedan


def test_en_simulacion_no_borra_nada(db, raiz, camara, caplog):
    caplog.set_level(logging.INFO)
    for m in range(0, 180, 10):
        archivada(raiz, AHORA - timedelta(days=5, minutes=m))
    antes = archivos(raiz)
    [r] = cs.limpiar(db, AHORA)  # Sin indicarlo: manda la configuración, que empieza en simulación
    assert r.simulada and r.borradas == 14 and r.total == 18
    assert archivos(raiz) == antes
    assert "Limpieza SIMULADA de la cámara 1: borraría 14 de 18" in caplog.text


def test_borra_lo_que_anuncia_la_simulacion(db, raiz, camara):
    for m in range(0, 180, 10):
        archivada(raiz, AHORA - timedelta(days=5, minutes=m))
    archivada(raiz, AHORA - timedelta(days=400))
    reciente = archivada(raiz, AHORA - timedelta(hours=1))
    ajeno = raiz / "archivo" / "1" / "2020" / "notas.txt"
    ajeno.parent.mkdir()
    ajeno.write_text("no es una imagen")
    [simulada] = cs.limpiar(db, AHORA, simular=True)
    [real] = cs.limpiar(db, AHORA, simular=False)
    assert (real.borradas, real.bytes, real.dias) == (simulada.borradas, simulada.bytes, simulada.dias)
    assert real.borradas == 15
    assert reciente.exists() and ajeno.exists()
    assert not (raiz / "archivo" / "1" / "2025").exists(), "La carpeta vacía también se quita"
    assert cs.limpiar(db, AHORA, simular=False)[0].borradas == 0


def test_la_limpieza_respeta_24_horas_tras_el_cambio_de_hora(db, raiz, camara):
    """CAM-13: el 29 de marzo tiene 23 horas, así que hoy y ayer suman menos de 24."""
    ahora = datetime(2026, 3, 30, 0, 30, tzinfo=MADRID).astimezone(UTC)
    fuera, _, dentro = [archivada(raiz, ahora - timedelta(hours=24) + timedelta(minutes=m)) for m in (-5, 5, 10)]
    archivada(raiz, ahora - timedelta(hours=24, minutes=20))  # La primera de esa hora
    assert cs.limpiar(db, ahora, simular=False)[0].borradas == 1
    assert dentro.exists() and not fuera.exists()


def test_una_zona_mal_escrita_no_para_a_las_demas(db, raiz, camara, caplog):
    otro = crear_club(db, "otro", crear_usuario(db, "otra"))
    otro.zona_horaria = "Marte/Olympus"
    db.commit()
    cfg.dar_de_alta(db, 2, "otro", "Rara")
    assert [r.numero for r in cs.limpiar(db, AHORA)] == [1]
    assert "Cámara 2: no se ha podido limpiar" in caplog.text


# ==================== ESPACIO ====================

@pytest.fixture
def correos(monkeypatch):
    enviados = []

    async def enviar(email, usado, maximo):
        enviados.append(email)

    monkeypatch.setattr(EmailService, "enviar_aviso_espacio_camaras", enviar)
    return enviados


def maximo(monkeypatch, bytes_):
    monkeypatch.setattr(settings, "camaras_max_gb", bytes_ / 1e9)


def test_al_llegar_al_maximo_borra_lo_mas_antiguo(db, raiz, camara, correos, monkeypatch):
    """CAM-14: también con la limpieza en simulación, y contando lo pendiente en la entrada."""
    maximo(monkeypatch, 500)
    rutas = [archivada(raiz, AHORA - timedelta(days=d), b"x" * 100, numero=n) for d, n in ((9, 1), (8, 2), (7, 1), (6, 1))]
    llega(raiz, AHORA, b"x" * 250)
    assert settings.camaras_limpieza_simulada
    assert cs.controlar_espacio(db, AHORA) == 450
    assert [r.exists() for r in rutas] == [False, False, True, True]


def test_nunca_borra_las_ultimas_24_horas(db, raiz, camara, correos, monkeypatch, caplog):
    """CAM-13, CAM-14."""
    maximo(monkeypatch, 50)
    ruta = archivada(raiz, AHORA - timedelta(hours=23), b"x" * 100)
    assert cs.controlar_espacio(db, AHORA) == 100
    assert ruta.exists()
    assert "siguen por encima" in caplog.text


def test_avisa_una_vez_al_80_por_ciento(db, raiz, camara, correos, monkeypatch):
    """CAM-14."""
    crear_usuario(db, "normal")
    maximo(monkeypatch, 1000)
    ruta = archivada(raiz, AHORA, b"x" * 799)
    cs.controlar_espacio(db, AHORA)
    assert correos == []
    ruta.write_bytes(b"x" * 800)
    cs.controlar_espacio(db, AHORA)
    cs.controlar_espacio(db, AHORA)
    assert correos == ["admin@example.com"]
    ruta.write_bytes(b"x" * 100)
    cs.controlar_espacio(db, AHORA)
    ruta.write_bytes(b"x" * 900)
    cs.controlar_espacio(db, AHORA)
    assert len(correos) == 2


def test_si_el_aviso_no_sale_se_repite(db, raiz, camara, monkeypatch, caplog):
    maximo(monkeypatch, 100)
    archivada(raiz, AHORA, b"x" * 90)
    intentos = []

    async def falla(*_):
        intentos.append(1)
        raise ErrorEmail("No hay servidor de correo configurado.")

    monkeypatch.setattr(EmailService, "enviar_aviso_espacio_camaras", falla)
    cs.controlar_espacio(db, AHORA)
    cs.controlar_espacio(db, AHORA)
    assert len(intentos) == 2
    assert "Aviso de espacio sin enviar" in caplog.text


# ==================== FICHA, COPIAS Y TAREAS ====================

ANTERIORES = [
    ({"activa": True, "recogida_activa": False, "url_recogida": None}, "ftp"),
    ({"activa": True, "recogida_activa": False, "url_recogida": "x"}, "ftp"),
    ({"activa": True, "recogida_activa": True, "url_recogida": "x"}, "http"),
    ({"activa": False, "recogida_activa": True, "url_recogida": "x"}, "desactivada"),
    ({"activa": True}, "ftp"),  # de antes de la recogida por URL
]


def test_alta(db, raiz, camara):
    for numero, slug in ((1, "ranchito"), (3, "ranchito"), (2, "no-existe")):
        with pytest.raises(ReglaIncumplida):
            cfg.dar_de_alta(db, numero, slug, "X")
    db.add(Camara(club_id=camara.club_id, numero=3, nombre="X"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_no_hereda_las_imagenes_de_otro_club(db, raiz, club):
    archivada(raiz, AHORA)
    with pytest.raises(ReglaIncumplida, match="de antes"):
        cfg.dar_de_alta(db, 1, "ranchito", "Pista")
    assert cfg.dar_de_alta(db, 1, "ranchito", "Pista", conservar_imagenes=True).origen == "ftp"


def test_la_ficha_entra_en_la_copia_y_las_imagenes_no(db, raiz, camara):
    """CAM-16."""
    llega(raiz, AHORA)
    cs.archivar(db)
    copia = json.loads(json.dumps(data_transfer.export_to_dict(db)))
    assert [c["nombre"] for c in copia["tables"]["camaras"]] == ["Pista"]
    assert "2330" not in json.dumps(copia["tables"]["camaras"]).replace("23:30", "")
    data_transfer.import_from_dict(db, copia)
    assert db.query(Camara).one().ultima_imagen_en.replace(tzinfo=UTC) == AHORA


@pytest.mark.parametrize("antes, origen", ANTERIORES)
def test_restaurar_una_copia_anterior_a_los_origenes(db, camara, antes, origen):
    """ORI-15: una cámara desactivada no vuelve a verse."""
    copia = json.loads(json.dumps(data_transfer.export_to_dict(db)))
    fila = copia["tables"]["camaras"][0]
    del fila["origen"]
    fila.update(antes)
    data_transfer.import_from_dict(db, copia)
    assert db.query(Camara).one().origen == origen


def test_una_copia_actual_conserva_el_origen(db, camara):
    camara.origen = "desactivada"
    db.commit()
    data_transfer.import_from_dict(db, json.loads(json.dumps(data_transfer.export_to_dict(db))))
    assert db.query(Camara).one().origen == "desactivada"


@pytest.mark.parametrize("carpeta, programadas", [
    ("", set()), ("/camaras", {"camaras_archivar", "camaras_espacio", "camaras_limpieza", "camaras_animacion_dia", "camaras_recoger"})])
def test_sin_carpeta_no_se_programa_nada(monkeypatch, carpeta, programadas):
    """CAM-28."""
    monkeypatch.setattr(settings, "camaras_dir", carpeta)
    registro = logging.getLogger("apscheduler.executors.default")
    nivel = registro.level
    SchedulerService.start()
    try:
        tareas = {t["id"] for t in SchedulerService.get_status()["jobs"]}
    finally:
        SchedulerService.shutdown()
        registro.setLevel(nivel)
    assert "backups_automaticos" in tareas
    assert {t for t in tareas if t.startswith("camaras")} == programadas


def test_archiva_a_tiempo(monkeypatch):
    """CAM-10: disponible en menos de un minuto."""
    monkeypatch.setattr(settings, "camaras_dir", "/camaras")
    tareas = {}

    class Falso:
        def add_job(self, id, trigger, **_):
            tareas[id] = trigger

    registro = logging.getLogger("apscheduler.executors.default")
    nivel = registro.level
    SchedulerService._programar_camaras(Falso())
    registro.setLevel(nivel)
    assert tareas["camaras_archivar"].interval < timedelta(seconds=60)


def test_si_falta_la_carpeta_la_tarea_lo_registra_y_no_falla(monkeypatch, caplog, camara, raiz):
    monkeypatch.setattr(settings, "camaras_dir", str(raiz / "no-montada"))
    SchedulerService._job_archivar_camaras()
    SchedulerService._job_limpiar_camaras()
    SchedulerService._job_espacio_camaras()
    assert caplog.text.count("CAMARAS_DIR) no está disponible") >= 3
    assert not (raiz / "no-montada").exists()


def test_ordenes_del_servidor(db, raiz, club, capsys):
    orden.main(["alta", "1", "--club", "ranchito", "--nombre", "Pista"])
    with pytest.raises(SystemExit, match="ya está dada de alta"):
        orden.main(["alta", "1", "--club", "ranchito", "--nombre", "Pista"])
    orden.main(["lista"])
    base = datetime.now(UTC).replace(minute=0) - timedelta(days=5)
    for m in range(3):
        archivada(raiz, base + timedelta(minutes=m))
    orden.main(["simular-limpieza"])
    salida = capsys.readouterr().out
    assert "1  Pista  ftp  última imagen (UTC): ninguna" in salida
    orden.main(["alta", "2", "--club", "ranchito", "--nombre", "Cielo", "--origen", "desactivada"])
    orden.main(["lista"])
    assert "2  Cielo  desactivada  última" in capsys.readouterr().out  # ORI-16
    assert re.search(r"Cámara 1: borraría 2 de 3 imágenes.*\n  \d\d/\d\d/\d{4}: de 3 quedan 1", salida)
    assert len(archivos(raiz)) == 3
