#!/usr/bin/env bash
# Prueba el contenedor tal como se despliega: alta, subida por los dos modos pasivos y nada más que subir.
# La usa CI. Necesita Docker, curl y sudo, y el puerto 21 libre: no lanzarla en producción.
set -euo pipefail
cd "$(dirname "$0")"
raiz=$(mktemp -d)
chmod 755 "$raiz"
export FTP_IP_PUBLICA=127.0.0.1 FTP_MIN_LIBRE_GB=0 CAMARAS_ENTRADA="$raiz/entrada" FTP_CONFIG="$raiz/ftp"
export COMPOSE_PROJECT_NAME=piarapp-ftp-prueba
trap 'docker compose logs ftp || true; docker compose down || true; sudo rm -rf "$raiz"' EXIT
fallo() { echo "FALLO: $1" >&2; exit 1; }

sudo install -d -o 10001 -g 10001 -m 750 "$CAMARAS_ENTRADA" "$FTP_CONFIG"
docker compose build ftp
clave=$(docker compose run --rm alta 1 | sed -n 's/^Contraseña: *//p')
[ -n "$clave" ] || fallo "el alta no ha dado contraseña"
# Linux usa también estos puertos para conexiones salientes. Reservarlos no libera los que ya estén en uso
sudo sysctl -w net.ipv4.ip_local_reserved_ports=50000-50019
for intento in 1 2 3 4 5 6; do
  # Si un arranque falla por un puerto ocupado, Docker puede volver a arrancar ese contenedor sin publicarlos
  docker compose up -d --wait --force-recreate ftp && break
  [ "$intento" -lt 6 ] || fallo "el contenedor no arranca"
  sleep 15
done

head -c 300000 /dev/urandom > "$raiz/foto.jpg"
curl -sS --max-time 20 -u "camara1:$clave" -T "$raiz/foto.jpg" ftp://127.0.0.1/1/foto.jpg
curl -sS --max-time 20 -u "camara1:$clave" --disable-epsv --ftp-create-dirs -T "$raiz/foto.jpg" ftp://127.0.0.1/1/2026/12/foto.jpg
sleep 1
subidas=$(sudo find "$CAMARAS_ENTRADA/1" -name '*.jpg' -size 300000c | wc -l)
[ "$subidas" -eq 2 ] || fallo "se esperaban 2 imágenes y hay $subidas"

curl -s --max-time 20 -u "camara1:$clave" ftp://127.0.0.1/1/ && fallo "ha dejado listar"
curl -s --max-time 20 -u "camara1:$clave" ftp://127.0.0.1/1/foto.jpg -o /dev/null && fallo "ha dejado descargar"
curl -s --max-time 20 -u "camara1:$clave" -T "$raiz/foto.jpg" ftp://127.0.0.1/2/foto.jpg && fallo "ha dejado subir a la otra cámara"
[ "$(docker inspect -f '{{.Config.User}}' "$(docker compose ps -q ftp)")" = "10001:10001" ] || fallo "tiene privilegios"

antes=$(date +%s)
docker compose stop ftp
[ $(($(date +%s) - antes)) -lt 8 ] || fallo "no atiende la orden de parar"
echo "Contenedor correcto"
