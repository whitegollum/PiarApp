import pytest

from config import desde_entorno


def test_valores_por_defecto(monkeypatch):
    for v in ("FTP_IP_PUBLICA", "FTP_PUERTOS_PASIVOS", "FTP_MAX_ENTRADA_MB", "FTP_MIN_LIBRE_GB"):
        monkeypatch.delenv(v, raising=False)
    a = desde_entorno()
    assert list(a.puertos_pasivos) == list(range(50000, 50020))
    assert (a.max_imagen, a.max_entrada, a.min_libre) == (5 * 2**20, 500 * 2**20, 5 * 2**30)


def test_la_ip_publica_no_puede_ser_un_nombre(monkeypatch):
    monkeypatch.setenv("FTP_IP_PUBLICA", "ftp.ejemplo.org")
    with pytest.raises(ValueError):
        desde_entorno()


def test_anuncia_la_ip_publica_y_los_puertos_configurados(crear):
    """CAM-1: detrás de Docker, la cámara tiene que recibir la dirección del servidor, no la del contenedor."""
    f = crear(ip_publica="203.0.113.7", puertos_pasivos=range(50000, 50020)).conectar()
    numeros = f.sendcmd("PASV").split("(")[1].split(")")[0].split(",")
    assert ".".join(numeros[:4]) == "203.0.113.7"
    assert 50000 <= int(numeros[4]) * 256 + int(numeros[5]) < 50020
