"""Recogida de imágenes por URL: PiarApp pide la foto a la cámara, en lugar de recibirla por FTP.

La URL la escribe un administrador de club, así que no puede servir para llegar a la red del servidor,
y suele llevar la clave de la cámara: se guarda cifrada y no se escribe en respuestas ni registros.

    CAMARAS_DIR/recogida/<n>/<hora UTC>-<aleatorio>.jpg    de aquí la toma el mismo archivado que las del FTP
"""
import ipaddress
import logging
import os
import secrets
import shutil
import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import httpcore
import httpx
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.config import settings
from app.models.camara import Camara
from app.services import camaras_service
from app.utils.errores import ReglaIncumplida

logger = logging.getLogger(__name__)
# Anotan la URL completa de cada petición, con la clave de la cámara
for _nombre in ("httpx", "httpcore"):
    logging.getLogger(_nombre).setLevel(logging.WARNING)

MAX_URL = 2000
ESPERA = 5  # segundos sin recibir nada
PLAZO = 20  # segundos en total
MIN_LIBRE = 5 * 10**9  # como el servidor FTP: por debajo, el disco es para la base de datos

# Direcciones IPv6 que llevan dentro una IPv4: podría ser interna
_IPV6_CON_IPV4 = [ipaddress.ip_network(r) for r in ("64:ff9b::/96", "64:ff9b:1::/48", "2002::/16", "2001::/32")]


class UrlNoValida(Exception):
    """El mensaje se puede enseñar."""


class ErrorRecogida(Exception):
    """No se ha obtenido una imagen. El mensaje se puede enseñar y nunca lleva la URL."""


# ==================== LA URL ====================

def validar_url(texto: str) -> httpx.URL:
    if len(texto) > MAX_URL:
        raise UrlNoValida("La dirección es demasiado larga")
    try:
        url = httpx.URL(texto)
        valida = url.scheme in ("http", "https") and bool(url.host)
    except (httpx.InvalidURL, ValueError):
        valida = False
    if not valida:
        raise UrlNoValida("La dirección tiene que empezar por http:// o https://")
    return url


def _cifrador() -> Fernet:
    if not settings.camaras_clave_cifrado:
        raise ReglaIncumplida("Falta la clave de cifrado de las cámaras en el servidor (CAMARAS_CLAVE_CIFRADO)")
    try:
        return Fernet(settings.camaras_clave_cifrado)
    except ValueError as error:
        raise ReglaIncumplida("La clave de cifrado de las cámaras (CAMARAS_CLAVE_CIFRADO) no es válida") from error


def cifrar(url: str) -> str:
    return _cifrador().encrypt(url.encode()).decode()


def descifrar(cifrada: str) -> str:
    try:
        return _cifrador().decrypt(cifrada.encode()).decode()
    except InvalidToken as error:
        raise ReglaIncumplida("La dirección se guardó con otra clave de cifrado: vuelve a escribirla") from error


def servidor(camara: Camara) -> str | None:
    """Lo único de la URL que se enseña."""
    if not camara.url_recogida:
        return None
    try:
        return httpx.URL(descifrar(camara.url_recogida)).host
    except ReglaIncumplida:
        return None


def configurar(db: Session, camara: Camara, url: str | None, activa: bool | None) -> None:
    """Sin URL, conserva la que había; vacía, la borra. Con la recogida activa el origen es HTTP; parada, FTP."""
    if url is not None:
        url = url.strip()
        if url:
            validar_url(url)
        camara.url_recogida = cifrar(url) if url else None
        camara.recogida_intento_en = camara.recogida_error = None
    if activa and not camara.url_recogida and url != "":
        raise ReglaIncumplida("Escribe la dirección de la imagen antes de activar la recogida")
    if activa is not None:
        camara.origen = "http" if activa else "ftp"
    if camara.origen == "http" and not camara.url_recogida:
        camara.origen = "ftp"
    db.commit()


# ==================== DESCARGA ====================

def _redes_permitidas() -> list:
    try:
        return [ipaddress.ip_network(r.strip(), strict=False)
                for r in settings.camaras_redes_permitidas.split(",") if r.strip()]
    except ValueError as error:
        raise ErrorRecogida("CAMARAS_REDES_PERMITIDAS está mal escrita en el servidor") from error


def ip_permitida(texto: str, redes: list) -> bool:
    ip = ipaddress.ip_address(texto.split("%")[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip
    if any(ip.version == red.version and ip in red for red in redes):
        return True
    if ip.version == 6 and any(ip in red for red in _IPV6_CON_IPV4):
        return False
    return ip.is_global and not ip.is_multicast


class _Conexion(httpcore.NetworkBackend):
    """Conecta solo con la dirección que ha comprobado, y corta todo al cumplirse el plazo."""

    def __init__(self) -> None:
        self._limite = time.monotonic() + PLAZO
        self._redes = _redes_permitidas()
        self._real = httpcore.SyncBackend()

    def queda(self, espera: float | None = None) -> float:
        resto = self._limite - time.monotonic()
        if resto <= 0:
            raise httpcore.ReadTimeout()
        return min(resto, espera or ESPERA)

    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        try:
            encontradas = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except (OSError, UnicodeError) as error:
            raise ErrorRecogida("No se encuentra ese servidor") from error
        ips = list(dict.fromkeys(e[4][0] for e in encontradas))
        if not ips or not all(ip_permitida(ip, self._redes) for ip in ips):
            raise ErrorRecogida("La dirección es de una red interna, y no está permitida")
        for ip in ips:
            try:
                return _Flujo(self._real.connect_tcp(ip, port, self.queda(timeout), local_address, socket_options), self)
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as error:
                fallo = error  # Puede tener IPv6 y el servidor no: se prueba la siguiente
        raise fallo


class _Flujo(httpcore.NetworkStream):
    def __init__(self, real: httpcore.NetworkStream, conexion: _Conexion) -> None:
        self._real, self._conexion = real, conexion

    def read(self, max_bytes, timeout=None):
        return self._real.read(max_bytes, self._conexion.queda(timeout))

    def write(self, buffer, timeout=None):
        self._real.write(buffer, self._conexion.queda(timeout))

    def start_tls(self, ssl_context, server_hostname=None, timeout=None):
        return _Flujo(self._real.start_tls(ssl_context, server_hostname, self._conexion.queda(timeout)), self._conexion)

    def close(self):
        self._real.close()

    def get_extra_info(self, info):
        return self._real.get_extra_info(info)


class _Cuerpo(httpx.SyncByteStream):
    def __init__(self, respuesta: httpcore.Response) -> None:
        self._respuesta = respuesta

    def __iter__(self):
        yield from self._respuesta.stream

    def close(self) -> None:
        self._respuesta.close()


class _Transporte(httpx.BaseTransport):
    """El de httpx no deja elegir cómo se conecta."""

    def __init__(self) -> None:
        self._pool = httpcore.ConnectionPool(
            ssl_context=httpx.create_ssl_context(trust_env=False), network_backend=_Conexion())

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        url = request.url
        respuesta = self._pool.handle_request(httpcore.Request(
            method=request.method,
            url=httpcore.URL(scheme=url.raw_scheme, host=url.raw_host, port=url.port, target=url.raw_path),
            headers=request.headers.raw, content=request.stream, extensions=request.extensions))
        return httpx.Response(respuesta.status, headers=respuesta.headers, stream=_Cuerpo(respuesta),
                              extensions=respuesta.extensions)

    def close(self) -> None:
        self._pool.close()


def _pedir(cliente: httpx.Client, url: httpx.URL, auth: httpx.Auth | None) -> tuple[httpx.Response, bytes]:
    with cliente.stream("GET", url, auth=auth) as respuesta:
        datos = bytearray()
        if respuesta.status_code == 200:
            # Sin descomprimir: un cuerpo comprimido puede ocupar mil veces más
            for trozo in respuesta.iter_raw():
                datos += trozo
                if len(datos) > camaras_service.MAX_BYTES:
                    raise ErrorRecogida("La imagen ocupa más de 5 MB")
        return respuesta, bytes(datos)


def descargar(texto: str) -> bytes:
    """Devuelve un JPEG comprobado, o lanza ErrorRecogida con un motivo que se entienda."""
    try:
        url = validar_url(texto)
    except UrlNoValida as error:
        raise ErrorRecogida(str(error)) from error
    usuario, clave = url.username, url.password
    # Con la cuenta en la URL, httpx la enviaría sin que la pidan, también a una cámara que usa digest
    url = url.copy_with(userinfo=b"")
    try:
        with httpx.Client(transport=_Transporte(), timeout=ESPERA, follow_redirects=False, trust_env=False,
                          headers={"Accept-Encoding": "identity", "User-Agent": "PiarApp"}) as cliente:
            respuesta, datos = _pedir(cliente, url, None)
            if respuesta.status_code == 401 and usuario:
                digest = "digest" in respuesta.headers.get("www-authenticate", "").lower()
                clase = httpx.DigestAuth if digest else httpx.BasicAuth
                respuesta, datos = _pedir(cliente, url, clase(usuario, clave))
    except (httpx.TimeoutException, httpcore.TimeoutException) as error:
        raise ErrorRecogida("La cámara no responde a tiempo") from error
    except (httpx.HTTPError, httpcore.NetworkError, httpcore.ProtocolError, httpcore.UnsupportedProtocol,
            KeyError, NotImplementedError) as error:  # Las dos últimas: un digest que httpx no conoce
        if _es_del_certificado(error):
            raise ErrorRecogida("El certificado https de la cámara no es válido") from error
        raise ErrorRecogida("No se puede conectar con la cámara") from error

    estado = respuesta.status_code
    if estado == 401:
        raise ErrorRecogida("La cámara rechaza el usuario o la clave" if usuario else "La cámara pide usuario y clave")
    if 300 <= estado < 400:
        raise ErrorRecogida("La cámara envía a otra dirección, y no se sigue: escribe la definitiva")
    if estado != 200:
        raise ErrorRecogida(f"La cámara responde con el error {estado}")
    try:
        camaras_service.comprobar_imagen(datos)
    except camaras_service.ImagenNoValida as error:
        raise ErrorRecogida("Lo que devuelve la cámara no es una imagen JPEG válida") from error
    return datos


def _es_del_certificado(error: BaseException | None) -> bool:
    while error:
        if isinstance(error, ssl.SSLCertVerificationError):
            return True
        error = error.__cause__ or error.__context__
    return False


# ==================== TAREA ====================

def _recoger_una(numero: int, cifrada: str, ahora: datetime) -> str | None:
    """Deja la imagen lista para archivar. Devuelve el motivo si no ha podido."""
    try:
        carpeta = camaras_service.carpeta_recogida(numero)
        carpeta.mkdir(parents=True, exist_ok=True)
        for resto in carpeta.glob("*.parcial"):  # De una parada a medias
            resto.unlink()
        if shutil.disk_usage(carpeta).free < MIN_LIBRE:
            return "Queda poco espacio en el servidor"
        datos = descargar(descifrar(cifrada))
        parcial = carpeta / f"{ahora:%Y%m%dT%H%M%S%f}Z-{secrets.token_hex(4)}.parcial"
        parcial.write_bytes(datos)
        os.replace(parcial, parcial.with_suffix(".jpg"))
        return None
    except (ErrorRecogida, ReglaIncumplida) as error:
        return str(error)
    except Exception as error:  # Frontera: una cámara no puede parar a la otra
        # Sin la traza, que podría llevar la URL
        logger.error("Cámara %s: fallo inesperado en la recogida: %s", numero, type(error).__name__)
        return "Ha fallado en el servidor"


def recoger(db: Session, ahora: datetime | None = None) -> int:
    """Pide una imagen a cada cámara con origen HTTP. Devuelve cuántas ha obtenido."""
    ahora = ahora or datetime.now(timezone.utc)
    camaras = db.query(Camara.numero, Camara.url_recogida, Camara.recogida_error).filter(
        Camara.origen == "http").all()
    db.rollback()  # Puede tardar: que no quede una transacción abierta
    if not camaras:
        return 0
    with ThreadPoolExecutor(len(camaras)) as hilos:  # A la vez: una lenta no retrasa a la otra
        motivos = list(hilos.map(lambda c: _recoger_una(c.numero, c.url_recogida, ahora), camaras))
    for camara, motivo in zip(camaras, motivos):
        # Si entretanto han cambiado la URL, el resultado ya no es suyo
        db.query(Camara).filter(Camara.numero == camara.numero, Camara.url_recogida == camara.url_recogida).update(
            {Camara.recogida_intento_en: ahora, Camara.recogida_error: motivo}, synchronize_session=False)
        if motivo != camara.recogida_error:  # Solo los cambios, no cada minuto
            if motivo:
                logger.warning("Cámara %s: recogida sin imagen. %s", camara.numero, motivo)
            else:
                logger.info("Cámara %s: la recogida vuelve a funcionar", camara.numero)
    db.commit()
    return motivos.count(None)
