#!/usr/bin/env bash
# Prueba el contenedor como se despliega: alta, subida por los dos modos pasivos y nada más que subir.
# Solo cambian los puertos pasivos, 20000-20019 en vez de 50000-50019. Linux da los de producción a conexiones
# salientes, y una del propio ejecutor de CI podía ocupar alguno. Los 20000 quedan fuera de ese rango (32768-60999).
# La usa CI. Necesita Docker, curl y sudo, y el puerto 21 libre: no lanzarla en producción.
set -euo pipefail
cd "$(dirname "$0")"
raiz=$(mktemp -d)
chmod 755 "$raiz"
export FTP_IP_PUBLICA=127.0.0.1 FTP_MIN_LIBRE_GB=0 CAMARAS_ENTRADA="$raiz/entrada" FTP_CONFIG="$raiz/ftp"
export COMPOSE_PROJECT_NAME=piarapp-ftp-prueba
compose() { docker compose --project-directory . -f "$raiz/docker-compose.yml" "$@"; }
trap 'compose logs ftp || true; compose down || true; sudo rm -rf "$raiz"' EXIT
fallo() { echo "FALLO: $1" >&2; exit 1; }

# Se parte del archivo de producción para probar todo lo demás tal cual: el rango va en la variable y,
# dos veces, en los puertos publicados
sed 's/50000-50019/20000-20019/g' docker-compose.yml > "$raiz/docker-compose.yml"
[ "$(grep -o '20000-20019' "$raiz/docker-compose.yml" | wc -l)" -eq 3 ] || fallo "han cambiado los puertos pasivos de docker-compose.yml"

sudo install -d -o 10001 -g 10001 -m 750 "$CAMARAS_ENTRADA" "$FTP_CONFIG"
compose build ftp
clave=$(compose run --rm alta 1 | sed -n 's/^Contraseña: *//p')
[ -n "$clave" ] || fallo "el alta no ha dado contraseña"
if ! compose up -d --wait ftp; then
  echo "Rango de puertos salientes: $(cat /proc/sys/net/ipv4/ip_local_port_range). Quién usa los de la prueba:"
  sudo ss -tanp '( sport = :21 or ( sport >= :20000 and sport <= :20019 ) )' || true
  fallo "el contenedor no arranca"
fi

head -c 300000 /dev/urandom > "$raiz/foto.jpg"
curl -sS --max-time 20 -u "camara1:$clave" -T "$raiz/foto.jpg" ftp://127.0.0.1/1/foto.jpg
curl -sS --max-time 20 -u "camara1:$clave" --disable-epsv --ftp-create-dirs -T "$raiz/foto.jpg" ftp://127.0.0.1/1/2026/12/foto.jpg
sleep 1
subidas=$(sudo find "$CAMARAS_ENTRADA/1" -name '*.jpg' -size 300000c | wc -l)
[ "$subidas" -eq 2 ] || fallo "se esperaban 2 imágenes y hay $subidas"

curl -s --max-time 20 -u "camara1:$clave" ftp://127.0.0.1/1/ && fallo "ha dejado listar"
curl -s --max-time 20 -u "camara1:$clave" ftp://127.0.0.1/1/foto.jpg -o /dev/null && fallo "ha dejado descargar"
curl -s --max-time 20 -u "camara1:$clave" -T "$raiz/foto.jpg" ftp://127.0.0.1/2/foto.jpg && fallo "ha dejado subir a la otra cámara"
[ "$(docker inspect -f '{{.Config.User}}' "$(compose ps -q ftp)")" = "10001:10001" ] || fallo "tiene privilegios"

antes=$(date +%s)
compose stop ftp
[ $(($(date +%s) - antes)) -lt 8 ] || fallo "no atiende la orden de parar"
echo "Contenedor correcto"
