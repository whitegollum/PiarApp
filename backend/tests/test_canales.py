"""Reserva de canales de vuelo, para socios y para invitados con QR."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import text

from app.database.db import SessionLocal, engine
from app.models.canal import CanalOcupacion
from app.models.club import Club
from app.models.invitado import InvitadoSesion
from app.services import canal_service, data_transfer, invitado_service
from app.services.canal_service import CanalService, interferencia
from app.services.invitado_service import InvitadoService
from app.services.scheduler_service import SchedulerService
from app.utils.errores import Conflicto
from tests.ayudas import cabeceras, crear_club, crear_usuario, unir


def reserva(sub, tec):
    """Lo que envía la aplicación. Sin nada, como las versiones anteriores, no hay cuerpo."""
    return {k: v for k, v in (("sub_canal", sub), ("tecnologia", tec)) if v} or None


class Socio:
    es_invitado = False

    def __init__(self, client, db, club, nombre):
        self.client, self.club, self.nombre = client, club, nombre
        self.usuario = crear_usuario(db, nombre)
        unir(db, self.usuario, club)
        self.cabeceras = cabeceras(self.usuario)
        self.canal = None

    def _post(self, resto, json=None):
        return self.client.post(f"/api/clubes/{self.club.id}/canales/{resto}", json=json, headers=self.cabeceras)

    def entrar(self, canal, sub=None, tec=None):
        r = self._post(f"{canal}/ocupar", reserva(sub, tec))
        if r.status_code == 200:
            self.canal = canal
        return r

    def salir(self):
        return self._post(f"{self.canal}/liberar")

    def vuelo(self):
        return self._post(f"{self.canal}/vuelo")

    def cambiar_a(self, tec):
        return self._post("tecnologia", {"tecnologia": tec})

    def despegar_en_servicio(self, sesion):
        CanalService.toggle_vuelo(sesion, self.club.id, self.canal, self.usuario.id)

    def panel(self):
        return self.client.get(f"/api/clubes/{self.club.id}/canales", headers=self.cabeceras)


class Invitado:
    es_invitado = True

    def __init__(self, client, db, club, nombre):
        club.token_qr = f"qr-{club.slug}"
        db.commit()
        r = client.post("/api/invitados/unirse", json={"token_qr": club.token_qr, "nombre": nombre})
        assert r.status_code == 200, r.text
        self.client, self.nombre, self.token = client, r.json()["nombre"], r.json()["token"]
        self.club = club
        self.ruta = f"/api/invitados/{self.token}/clubes/{club.id}"

    def entrar(self, canal, sub=None, tec=None):
        return self.client.post(f"{self.ruta}/canales/{canal}/ocupar", json=reserva(sub, tec))

    def salir(self):
        return self.client.post(f"{self.ruta}/liberar")

    def vuelo(self):
        return self.client.post(f"{self.ruta}/vuelo")

    def cambiar_a(self, tec):
        return self.client.post(f"{self.ruta}/tecnologia", json={"tecnologia": tec})

    def despegar_en_servicio(self, sesion):
        InvitadoService.toggle_vuelo(sesion, InvitadoService.obtener_sesion(sesion, self.token, self.club.id))

    def panel(self):
        return self.client.get(f"{self.ruta}/canales")


@pytest.fixture
def club(db):
    return crear_club(db, "ranchito", crear_usuario(db, "admin"))


@pytest.fixture(params=[(Socio, Socio), (Socio, Invitado), (Invitado, Socio), (Invitado, Invitado)],
                ids=["socio-socio", "socio-invitado", "invitado-socio", "invitado-invitado"])
def pareja(request, client, db, club):
    """Las reglas valen igual para cualquier combinación de pilotos."""
    uno, otro = request.param
    return uno(client, db, club, "Ana"), otro(client, db, club, "Luis")


@pytest.fixture(params=[Socio, Invitado], ids=["socio", "invitado"])
def piloto(request, client, db, club):
    return request.param(client, db, club, "Ana")


def ocupantes(quien):
    """{canal: {nombre: en_vuelo}}, solo con los canales que tienen a alguien."""
    r = quien.panel()
    assert r.status_code == 200, r.text
    canales = r.json()["canales"]
    assert [c["canal_numero"] for c in canales] == list(range(1, 9))
    return {c["canal_numero"]: {u["nombre"]: u["en_vuelo"] for u in c["usuarios"]} for c in canales if c["usuarios"]}


def bien(respuesta):
    assert respuesta.status_code == 200, respuesta.text


def test_cada_club_tiene_sus_canales(client, db, club):
    """CNL-1: ni se ve ni estorba lo que pasa en el mismo canal de otro club."""
    otro_club = crear_club(db, "vecino", crear_usuario(db, "otro-admin"))
    ana, luis = Socio(client, db, club, "Ana"), Socio(client, db, otro_club, "Luis")
    eva = Invitado(client, db, otro_club, "Eva")
    bien(ana.entrar(4))
    bien(ana.vuelo())
    assert ocupantes(luis) == {}
    bien(luis.entrar(4))
    bien(luis.vuelo())
    bien(luis.vuelo())
    bien(eva.entrar(4))
    bien(eva.vuelo())
    assert ocupantes(ana) == {4: {"Ana": True}}
    assert ocupantes(luis) == {4: {"Luis": False, eva.nombre: True}}


@pytest.mark.parametrize("canal", [0, 9])
def test_solo_hay_ocho_canales(piloto, canal):
    """CNL-1."""
    assert piloto.entrar(canal).status_code == 400
    assert ocupantes(piloto) == {}


def test_solo_los_socios_activos_del_club(client, db, club):
    """CNL-2."""
    ajeno, suspendido = crear_usuario(db, "ajeno"), crear_usuario(db, "suspendido")
    unir(db, suspendido, club, estado="suspendido")
    ruta = f"/api/clubes/{club.id}/canales"
    for metodo, camino in (("GET", ruta), ("POST", f"{ruta}/1/ocupar"), ("POST", f"{ruta}/1/vuelo"), ("POST", f"{ruta}/1/liberar"),
                           ("POST", f"{ruta}/tecnologia")):
        assert client.request(metodo, camino).status_code == 401
        for usuario in (ajeno, suspendido):
            assert client.request(metodo, camino, headers=cabeceras(usuario)).status_code == 403
    assert db.query(CanalOcupacion).count() == 0


def test_el_pase_de_invitado_solo_vale_en_su_club(client, db, club):
    """CNL-2."""
    otro_club = crear_club(db, "vecino", crear_usuario(db, "otro-admin"))
    eva = Invitado(client, db, club, "Eva")
    for token, club_id in ((eva.token, otro_club.id), ("inventado", club.id)):
        ruta = f"/api/invitados/{token}/clubes/{club_id}"
        for metodo, camino in (("GET", "canales"), ("POST", "canales/1/ocupar"), ("POST", "vuelo"), ("POST", "liberar"),
                               ("POST", "tecnologia")):
            assert client.request(metodo, f"{ruta}/{camino}", json={"tecnologia": "digital"} if metodo == "POST" else None).status_code == 404
    assert client.post("/api/invitados/unirse", json={"token_qr": "inventado"}).status_code == 400
    # El pase no abre la ruta de los socios
    assert client.get(f"/api/clubes/{club.id}/canales", headers={"Authorization": f"Bearer {eva.token}"}).status_code == 401
    assert ocupantes(eva) == {}


def test_el_panel_dice_quien_esta_y_quien_vuela(pareja):
    """CNL-3: los dos ven lo mismo."""
    ana, luis = pareja
    bien(ana.entrar(2))
    bien(luis.entrar(7))
    bien(luis.vuelo())
    for quien in pareja:
        canales = {c["canal_numero"]: c for c in quien.panel().json()["canales"]}
        for piloto, canal, volando in ((ana, 2, False), (luis, 7, True)):
            [visto] = canales[canal]["usuarios"]
            assert (visto["nombre"], visto["es_invitado"], visto["en_vuelo"]) == (piloto.nombre, piloto.es_invitado, volando)
            assert canales[canal]["en_vuelo"] is volando
            assert canales[canal]["piloto_volando"] == (piloto.nombre if volando else None)
        assert not any(canales[n]["usuarios"] for n in (1, 3, 4, 5, 6, 8))


def test_un_socio_sale_de_su_canal_antes_de_entrar_en_otro(client, db, club):
    """CNL-4."""
    ana = Socio(client, db, club, "Ana")
    bien(ana.entrar(1))
    assert ana.entrar(2).status_code == 409
    assert ocupantes(ana) == {1: {"Ana": False}}
    bien(ana.salir())
    bien(ana.entrar(2))
    assert ocupantes(ana) == {2: {"Ana": False}}


def test_un_invitado_cambia_de_canal_sin_salir(client, db, club):
    """CNL-4: deja el anterior y queda en tierra."""
    eva = Invitado(client, db, club, "Eva")
    bien(eva.entrar(1))
    bien(eva.vuelo())
    bien(eva.entrar(2))
    assert ocupantes(eva) == {2: {eva.nombre: False}}


def test_entrar_dos_veces_no_duplica(piloto):
    """CNL-4."""
    bien(piloto.entrar(3))
    bien(piloto.entrar(3))
    r = piloto.panel().json()["canales"][2]
    assert [u["nombre"] for u in r["usuarios"]] == [piloto.nombre]


def test_un_canal_compartido_se_vuela_por_turnos(pareja):
    """CNL-5, CNL-6."""
    ana, luis = pareja
    bien(ana.entrar(4))
    bien(luis.entrar(4))
    bien(ana.vuelo())
    assert luis.vuelo().status_code == 409
    assert ocupantes(luis) == {4: {ana.nombre: True, luis.nombre: False}}
    bien(ana.vuelo())
    bien(luis.vuelo())
    assert ana.vuelo().status_code == 409
    assert ocupantes(ana) == {4: {ana.nombre: False, luis.nombre: True}}


def test_se_puede_entrar_donde_otro_vuela_y_al_salir_queda_libre(pareja):
    """CNL-5, CNL-6."""
    ana, luis = pareja
    bien(ana.entrar(4))
    bien(ana.vuelo())
    bien(luis.entrar(4))
    assert luis.vuelo().status_code == 409
    bien(ana.salir())
    bien(luis.vuelo())
    assert ocupantes(luis) == {4: {luis.nombre: True}}


def test_aterrizar_se_puede_siempre(db, pareja):
    """CNL-6: también si, por un fallo, vuelan los dos en el mismo canal."""
    ana, luis = pareja
    bien(ana.entrar(4))
    bien(luis.entrar(4))
    db.query(CanalOcupacion).update({"en_vuelo": True})
    db.query(InvitadoSesion).update({"en_vuelo": True})
    db.commit()
    assert ocupantes(ana) == {4: {ana.nombre: True, luis.nombre: True}}
    bien(ana.vuelo())
    assert ocupantes(ana) == {4: {ana.nombre: False, luis.nombre: True}}


def test_no_se_despega_sin_canal(client, db, club):
    """CNL-6."""
    ana, eva = Socio(client, db, club, "Ana"), Invitado(client, db, club, "Eva")
    ana.canal = 1
    assert ana.vuelo().status_code == 409
    assert eva.vuelo().status_code == 409
    assert ocupantes(ana) == {}


def test_o4_5_y_o4_6_vuelan_a_la_vez(pareja):
    """CNL-7."""
    ana, luis = pareja
    bien(ana.entrar(5, "O4-5"))
    bien(luis.entrar(5, "O4-6"))
    bien(ana.vuelo())
    bien(luis.vuelo())
    assert ocupantes(ana) == {5: {ana.nombre: True, luis.nombre: True}}
    assert {u["nombre"]: u["sub_canal"] for u in ana.panel().json()["canales"][4]["usuarios"]} == {ana.nombre: "O4-5", luis.nombre: "O4-6"}


@pytest.mark.parametrize("de_ana, de_luis", [("O4-5", "O4-5"), ("O4-6", "O4-6"), (None, "O4-5"), ("O4-6", None)])
def test_el_resto_de_combinaciones_del_canal_5_se_estorban(pareja, de_ana, de_luis):
    """CNL-7: quien está en el 5 con otro sistema ocupa las dos frecuencias."""
    ana, luis = pareja
    bien(ana.entrar(5, de_ana))
    bien(luis.entrar(5, de_luis))
    bien(ana.vuelo())
    assert luis.vuelo().status_code == 409


@pytest.mark.parametrize("canal, sub", [(4, "O4-5"), (5, "O4-7")])
def test_subfrecuencia_que_no_es_de_ese_canal(piloto, canal, sub):
    """CNL-7."""
    assert piloto.entrar(canal, sub).status_code == 409
    assert ocupantes(piloto) == {}


def test_los_canales_de_los_socios_se_vacian_a_diario(client, db, club):
    """CNL-10: en todos los clubes. Un invitado activo conserva el suyo."""
    otro_club = crear_club(db, "vecino", crear_usuario(db, "otro-admin"))
    ana, luis = Socio(client, db, club, "Ana"), Socio(client, db, otro_club, "Luis")
    eva = Invitado(client, db, club, "Eva")
    for piloto in (ana, luis, eva):
        bien(piloto.entrar(3))
        bien(piloto.vuelo())
        bien(piloto.vuelo())
    SchedulerService._job_reset_canales()
    assert ocupantes(ana) == {3: {eva.nombre: False}}
    assert ocupantes(luis) == {}


def test_los_pases_de_invitado_sin_uso_se_borran(client, db, club):
    """CNL-10: a partir de 24 horas."""
    reciente, antiguo = Invitado(client, db, club, "Eva"), Invitado(client, db, club, "Leo")
    bien(reciente.entrar(1))
    bien(antiguo.entrar(2))
    for piloto, horas in ((reciente, 23), (antiguo, 25)):
        db.query(InvitadoSesion).filter_by(token=piloto.token).update({"last_active": datetime.utcnow() - timedelta(hours=horas)})
    db.commit()
    SchedulerService._job_limpiar_invitados()
    assert ocupantes(reciente) == {1: {reciente.nombre: False}}
    assert antiguo.panel().status_code == 404


def test_horas_de_la_limpieza(monkeypatch):
    """CNL-10: a las 4:00 y a las 4:30, en la zona de cada tarea, que hoy es la del servidor y no la de Madrid."""
    monkeypatch.setattr(BackgroundScheduler, "start", lambda self: None)
    monkeypatch.setattr(SchedulerService, "_scheduler", None)
    SchedulerService.start()
    tareas = {t.id: t for t in SchedulerService._scheduler.get_jobs()}
    for id, funcion, minuto in (("reset_canales_diario", SchedulerService._job_reset_canales, 0),
                                ("limpiar_invitados_diario", SchedulerService._job_limpiar_invitados, 30)):
        assert tareas[id].func == funcion
        siguiente = tareas[id].trigger.get_next_fire_time(None, datetime(2026, 7, 1, 12).astimezone())
        assert (siguiente.hour, siguiente.minute) == (4, minuto)


# ==================== INTERFERENCIAS ENTRE ANALÓGICOS Y DIGITALES ====================

A, D = "analogico", "digital"


def tecnologias(quien):
    return {u["nombre"]: u["tecnologia"] for c in quien.panel().json()["canales"] for u in c["usuarios"]}


# Los frontales repiten esta tabla en sus pruebas
@pytest.mark.parametrize("uno, otro, esperado", [
    ((4, None, A), (4, None, A), "segura"),
    ((4, None, D), (4, None, D), "segura"),
    ((4, None, A), (4, None, D), "segura"),
    ((4, None, None), (4, None, D), "segura"),
    ((5, "O4-5", D), (5, "O4-6", D), None),
    ((5, "O4-5", D), (5, "O4-5", D), "segura"),
    ((5, "O4-5", D), (5, None, A), "segura"),
    ((4, None, D), (3, None, A), "segura"),
    ((4, None, D), (5, None, A), "segura"),
    ((1, None, D), (2, None, A), "segura"),
    ((8, None, D), (7, None, A), "segura"),
    ((5, "O4-5", D), (4, None, A), "segura"),
    ((5, "O4-6", D), (4, None, A), "segura"),
    ((5, "O4-5", D), (6, None, A), "segura"),
    ((5, "O4-6", D), (6, None, A), "segura"),
    ((4, None, D), (5, None, D), None),
    ((4, None, A), (5, None, A), None),
    ((4, None, None), (5, None, A), "posible"),
    ((4, None, None), (5, None, D), "posible"),
    ((4, None, None), (5, None, None), "posible"),
    ((4, None, D), (2, None, A), None),
    ((4, None, D), (6, None, A), None),
    ((4, None, None), (6, None, A), None),
    ((1, None, D), (8, None, A), None),
])
def test_la_regla(uno, otro, esperado):
    """CNL-7, CNL-16, CNL-17, CNL-24, CNL-28: igual en los dos sentidos."""
    a, b = (SimpleNamespace(canal_numero=c, sub_canal=s, tecnologia=t) for c, s, t in (uno, otro))
    assert interferencia(a, b) == interferencia(b, a) == esperado


@pytest.mark.parametrize("de_ana, de_luis", [(D, A), (A, D)])
@pytest.mark.parametrize("canal_de_luis", [3, 5])
def test_no_se_despega_con_la_otra_tecnologia_al_lado(pareja, de_ana, de_luis, canal_de_luis):
    """CNL-16, CNL-19, CNL-20, CNL-22: entrar se puede, y el rechazo dice quién y dónde."""
    ana, luis = pareja
    bien(ana.entrar(4, tec=de_ana))
    bien(ana.vuelo())
    bien(luis.entrar(canal_de_luis, tec=de_luis))
    r = luis.vuelo()
    assert (r.status_code, r.json()) == (409, {"detail": f"{ana.nombre} está volando en el canal 4 (R4) e interfiere contigo"})
    assert ocupantes(luis) == {4: {ana.nombre: True}, canal_de_luis: {luis.nombre: False}}
    bien(ana.vuelo())
    bien(luis.vuelo())
    assert ana.vuelo().status_code == 409


def test_quien_esta_en_tierra_no_impide_despegar(pareja):
    """CNL-20: el que se queda sin poder despegar es el otro. Aterrizar se puede siempre."""
    ana, luis = pareja
    bien(ana.entrar(4, tec=D))
    bien(luis.entrar(5, tec=A))
    bien(luis.vuelo())
    assert ana.vuelo().status_code == 409
    bien(luis.vuelo())
    bien(ana.vuelo())


@pytest.mark.parametrize("de_ana, de_luis, canal_de_luis", [
    (D, D, 5), (A, A, 5), (D, A, 6), (D, A, 2), (None, A, 5), (D, None, 5), (None, None, 5)])
def test_el_resto_vuela_a_la_vez(pareja, de_ana, de_luis, canal_de_luis):
    """CNL-17, CNL-28: sin conocer la tecnología se avisa, pero no se impide."""
    ana, luis = pareja
    bien(ana.entrar(4, tec=de_ana))
    bien(luis.entrar(canal_de_luis, tec=de_luis))
    bien(ana.vuelo())
    bien(luis.vuelo())
    assert ocupantes(ana) == {4: {ana.nombre: True}, canal_de_luis: {luis.nombre: True}}


@pytest.mark.parametrize("sub", ["O4-5", "O4-6"])
@pytest.mark.parametrize("vecino", [4, 6])
def test_o4_es_digital_aunque_no_se_diga(pareja, sub, vecino):
    """CNL-24: también desde una versión anterior, que no envía la tecnología."""
    ana, luis = pareja
    bien(ana.entrar(5, sub))
    assert tecnologias(luis) == {ana.nombre: D}
    bien(luis.entrar(vecino, tec=A))
    bien(ana.vuelo())
    assert luis.vuelo().status_code == 409


def test_un_analogico_no_entra_en_una_frecuencia_de_o4(piloto):
    """CNL-24."""
    assert piloto.entrar(5, "O4-5", A).status_code == 409
    assert ocupantes(piloto) == {}
    bien(piloto.entrar(5, "O4-5", D))
    assert piloto.cambiar_a(A).status_code == 409
    assert tecnologias(piloto) == {piloto.nombre: D}


def test_se_nombra_antes_a_quien_esta_en_el_mismo_canal(client, db, club):
    """CNL-22."""
    ana, eva, luis = Socio(client, db, club, "Ana"), Invitado(client, db, club, "Eva"), Socio(client, db, club, "Luis")
    bien(ana.entrar(3, tec=D))
    bien(eva.entrar(4, tec=D))
    bien(luis.entrar(4, tec=A))
    bien(ana.vuelo())
    bien(eva.vuelo())
    assert luis.vuelo().json()["detail"].startswith(f"{eva.nombre} está volando en el canal 4")
    bien(eva.vuelo())
    assert luis.vuelo().json()["detail"].startswith("Ana está volando en el canal 3")


def test_no_hay_interferencias_entre_clubes(client, db, club):
    """CNL-1, CNL-16."""
    otro_club = crear_club(db, "vecino", crear_usuario(db, "otro-admin"))
    for clase, canal in ((Socio, 4), (Invitado, 5)):
        uno, otro = clase(client, db, club, f"Uno{canal}"), clase(client, db, otro_club, f"Otro{canal}")
        bien(uno.entrar(canal, tec=D))
        bien(uno.vuelo())
        bien(otro.entrar(9 - canal, tec=A))
        bien(otro.vuelo())
        bien(otro.salir())


def test_la_tecnologia_se_ve_y_se_borra_al_salir(db, pareja):
    """CNL-13, CNL-29."""
    ana, luis = pareja
    bien(ana.entrar(4, tec=D))
    bien(luis.entrar(7))
    assert tecnologias(ana) == tecnologias(luis) == {ana.nombre: D, luis.nombre: None}
    bien(ana.salir())
    assert db.query(CanalOcupacion).filter(CanalOcupacion.tecnologia.isnot(None)).count() == 0
    assert db.query(InvitadoSesion).filter(InvitadoSesion.tecnologia.isnot(None)).count() == 0
    bien(ana.entrar(4))
    assert tecnologias(luis)[ana.nombre] is None


def test_cambiar_de_tecnologia_en_el_canal(pareja):
    """CNL-14: los demás lo ven, y en vuelo no se puede."""
    ana, luis = pareja
    r = ana.cambiar_a(D)
    assert (r.status_code, r.json()["detail"]) == (409, "No estás en ningún canal")
    bien(ana.entrar(4))
    r = ana.cambiar_a(D)
    bien(r)
    assert r.json()["canales"][3]["usuarios"][0]["tecnologia"] == D
    assert tecnologias(luis) == {ana.nombre: D}
    bien(luis.entrar(5, tec=D))
    bien(luis.vuelo())
    bien(ana.vuelo())
    r = ana.cambiar_a(A)
    assert (r.status_code, r.json()["detail"]) == (409, "Aterriza antes de cambiar de gafas")
    assert tecnologias(luis)[ana.nombre] == D
    bien(ana.vuelo())
    bien(ana.cambiar_a(A))
    assert ana.vuelo().status_code == 409


def test_un_socio_vuelve_a_entrar_en_su_canal_con_otras_gafas(client, db, club):
    """CNL-13, CNL-14."""
    ana = Socio(client, db, club, "Ana")
    bien(ana.entrar(4, tec=A))
    bien(ana.entrar(4))
    assert tecnologias(ana) == {"Ana": A}
    bien(ana.entrar(4, tec=D))
    assert tecnologias(ana) == {"Ana": D}
    bien(ana.vuelo())
    assert ana.entrar(4, tec=A).status_code == 409
    assert tecnologias(ana) == {"Ana": D}


@pytest.mark.parametrize("valor", ["otra", "", 1, None])
def test_solo_hay_dos_tecnologias(piloto, valor):
    """CNL-13."""
    bien(piloto.entrar(4, tec=D))
    assert piloto.cambiar_a(valor).status_code == 422
    assert tecnologias(piloto) == {piloto.nombre: D}


def test_entrar_con_una_tecnologia_que_no_existe(piloto):
    """CNL-13."""
    assert piloto.entrar(4, tec="otra").status_code == 422
    assert ocupantes(piloto) == {}


def test_una_copia_anterior_a_la_tecnologia_se_puede_restaurar(client, db, club):
    """CNL-28."""
    ana, eva = Socio(client, db, club, "Ana"), Invitado(client, db, club, "Eva")
    bien(ana.entrar(4, tec=D))
    bien(eva.entrar(5, tec=A))
    copia = json.loads(json.dumps(data_transfer.export_to_dict(db)))
    data_transfer.import_from_dict(db, copia)
    assert tecnologias(ana) == {"Ana": D, eva.nombre: A}
    for tabla in ("canal_ocupaciones", "invitado_sesiones"):
        for fila in copia["tables"][tabla]:
            del fila["tecnologia"]
    data_transfer.import_from_dict(db, copia)
    assert tecnologias(ana) == {"Ana": None, eva.nombre: None}


# ==================== DESPEGUES A LA VEZ ====================

con_bloqueo_de_filas = pytest.mark.skipif(engine.dialect.name == "sqlite", reason="SQLite no bloquea filas")


def despegar_a_la_vez(pilotos, monkeypatch):
    """Los dos comprueban antes de que ninguno guarde, salvo que algo haga esperar a uno.

    Por HTTP no serviría: el servidor atiende estas rutas de una en una.
    """
    comprobar = CanalService.quien_impide_volar
    los_dos = threading.Barrier(2)

    def comprobar_y_esperar(db, piloto):
        impide = comprobar(db, piloto)
        try:
            los_dos.wait(timeout=1)
        except threading.BrokenBarrierError:
            pass
        return impide

    monkeypatch.setattr(CanalService, "quien_impide_volar", staticmethod(comprobar_y_esperar))

    def despegar(piloto):
        with SessionLocal() as sesion:
            try:
                piloto.despegar_en_servicio(sesion)
                return True
            except Conflicto:
                return False

    with ThreadPoolExecutor(2) as hilos:
        return list(hilos.map(despegar, pilotos))


@con_bloqueo_de_filas
@pytest.mark.parametrize("canal_de_luis, de_luis", [(5, A), (4, D)], ids=["vecinos", "mismo-canal"])
def test_de_dos_despegues_a_la_vez_solo_vale_uno(pareja, monkeypatch, canal_de_luis, de_luis):
    """CNL-23."""
    ana, luis = pareja
    bien(ana.entrar(4, tec=D))
    bien(luis.entrar(canal_de_luis, tec=de_luis))
    assert sorted(despegar_a_la_vez(pareja, monkeypatch)) == [False, True]
    assert sorted(v for canal in ocupantes(ana).values() for v in canal.values()) == [False, True]


@con_bloqueo_de_filas
def test_sin_el_bloqueo_despegarian_los_dos(pareja, monkeypatch):
    """CNL-23: si esta falla, la anterior ha dejado de provocar la carrera y no demuestra nada."""
    ana, luis = pareja
    bien(ana.entrar(4, tec=D))
    bien(luis.entrar(5, tec=A))
    for modulo in (canal_service, invitado_service):
        monkeypatch.setattr(modulo, "turno_del_club", lambda db, club_id: nullcontext())
    assert despegar_a_la_vez(pareja, monkeypatch) == [True, True]


@con_bloqueo_de_filas
def test_el_bloqueo_se_suelta_antes_de_cerrar_la_sesion(db, pareja):
    """CNL-23: si no, un despegue rechazado podría dejar parado el servidor entero."""
    ana, luis = pareja
    bien(ana.entrar(4, tec=D))
    bien(luis.entrar(5, tec=A))
    bien(ana.vuelo())
    with SessionLocal() as sesion:
        with pytest.raises(Conflicto):
            luis.despegar_en_servicio(sesion)
        # nowait: falla en vez de esperar si la otra sesión, aún abierta, conserva el bloqueo
        assert db.query(Club.id).filter(Club.id == ana.club.id).with_for_update(nowait=True).one()
        db.rollback()


@con_bloqueo_de_filas
def test_el_bloqueo_no_frena_a_otros_clubes_ni_lo_que_apunta_al_club(client, db, club):
    """CNL-23."""
    otro_club = crear_club(db, "vecino", crear_usuario(db, "otro-admin"))
    socio = crear_usuario(db, "nuevo")
    club_id, otro_id = club.id, otro_club.id
    with SessionLocal() as sesion, canal_service.turno_del_club(sesion, club_id):
        db.rollback()
        db.execute(text("SET LOCAL lock_timeout = '1s'"))
        with canal_service.turno_del_club(db, otro_id):
            pass
        db.execute(text("SET LOCAL lock_timeout = '1s'"))
        unir(db, socio, club)
