"""CAM-17: el usuario de una cámara solo puede subir."""
import ftplib
import io

import pytest
from pyftpdlib.handlers import FTPHandler

from conftest import IMAGEN
from servidor import DE_LA_BIBLIOTECA, PROPIAS

ARGUMENTOS = {"SITE CHMOD": "777 1/foto.jpg", "PORT": "127,0,0,1,200,10", "EPRT": "|1|127.0.0.1|9999|",
              "REST": "5", "MFMT": "20200101000000 1/foto.jpg"}
PROHIBIDAS = sorted(set(FTPHandler.proto_cmds) - DE_LA_BIBLIOTECA - set(PROPIAS)) + ["AUTH", "PBSZ", "PROT", "XSTAT"]


def test_la_lista_de_prohibidas_incluye_lo_importante():
    assert {"RETR", "LIST", "NLST", "MLSD", "MLST", "STAT", "SIZE", "MDTM", "DELE", "RMD", "RNFR", "RNTO",
            "APPE", "STOU", "REST", "PORT", "EPRT"} <= set(PROHIBIDAS)


@pytest.mark.parametrize("orden", PROHIBIDAS)
def test_ordenes_prohibidas(receptor, orden):
    """CAM-34 incluye AUTH, PBSZ y PROT: no se ofrece cifrado."""
    f = receptor.conectar()
    f.storbinary("STOR 1/foto.jpg", io.BytesIO(IMAGEN))
    receptor.esperar(lambda: [a.suffix for a in receptor.archivos()] == [".jpg"])
    nombre = receptor.archivos()[0].name
    for argumento in ("", ARGUMENTOS.get(orden, "1/foto.jpg"), f"1/{nombre}", f"/{nombre}", nombre):
        with pytest.raises(ftplib.error_perm, match="^550 No permitido"):
            f.sendcmd(f"{orden} {argumento}".strip())
    assert [a.name for a in receptor.archivos()] == [nombre]
    assert receptor.archivos()[0].read_bytes() == IMAGEN


def test_las_carpetas_no_revelan_ni_tocan_nada(receptor):
    f = receptor.conectar()
    antes = sorted(receptor.entrada.rglob("*"))
    assert f.cwd("no-existe") == f.cwd("/2") == f.cwd("../../../etc")
    f.mkd("nueva")
    assert sorted(receptor.entrada.rglob("*")) == antes


def test_pwd_dice_donde_esta(receptor):
    f = receptor.conectar()
    assert f.pwd() == "/"
    f.cwd("1/2026")
    assert f.pwd() == "/1/2026"
    f.cwd("..")
    assert f.pwd() == "/1"


def test_ruta_demasiado_larga(receptor):
    f = receptor.conectar()
    with pytest.raises(ftplib.error_perm, match="550"):
        for _ in range(10):
            f.cwd("x" * 100)


@pytest.mark.parametrize("orden", ["STOR 1/a.jpg", "PASV", "CWD 1", "LIST", "RETR 1/a.jpg", "MKD x", "PWD"])
def test_sin_identificarse_no_se_puede_nada(receptor, orden):
    f = ftplib.FTP()
    f.connect("127.0.0.1", receptor.servidor.address[1], timeout=5)
    with pytest.raises(ftplib.error_perm, match="530"):
        f.sendcmd(orden)
    assert receptor.archivos() == []


def test_feat_solo_anuncia_lo_que_hay(receptor):
    respuesta = receptor.conectar().sendcmd("FEAT")
    assert "EPSV" in respuesta
    assert not any(x in respuesta for x in ("SIZE", "MLST", "REST", "AUTH"))
