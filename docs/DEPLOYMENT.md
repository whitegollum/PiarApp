# 🚀 Guía de Despliegue - PIARAPP

Este documento describe cómo construir y ejecutar la aplicación usando Docker y Docker Compose.

## Requisitos previos

- Docker
- Docker Compose

## Estructura de Contenedores

La aplicación se compone de tres servicios orquestados:

1.  **Base de datos (`piar_postgres`)**:
    -   Basado en `postgres:16-alpine`.
    -   Persistencia en el volumen `piar_pgdata` (montado en `/var/lib/postgresql/data`).
    -   `healthcheck` con `pg_isready`; el backend espera a que esté `healthy`.
    -   Sin puerto publicado al host por defecto (solo accesible dentro de `piar-network`).
    -   Red: `piar-network`.

2.  **Backend (`piar_backend`)**:
    -   Basado en `python:3.11-slim`.
    -   Ejecuta Uvicorn en puerto 8000.
    -   Conecta a PostgreSQL vía `DATABASE_URL`. Aplica las migraciones de Alembic
        (`alembic upgrade head`) automáticamente al arrancar.
    -   Volúmenes: `piar_data` (`/app/data`, datos del agente y backups JSON) y
        `piar_uploads` (`/app/uploads`, ficheros subidos).
    -   Incluye agente IA nativo (módulo `app/agent/`).
    -   `depends_on: postgres` con `condition: service_healthy`.
    -   Red: `piar-network`.

3.  **Frontend (`piar_frontend`)**:
    -   Multi-stage build (`node:20-alpine` -> `nginx:alpine`).
    -   Sirve la aplicación React compilada (`dist`).
    -   Actúa como Reverse Proxy para la API (`/api/*` -> `backend:8000`).
    -   Expone el puerto 8587 en el host (mapeado al 80 interno).
    -   Red: `piar-network`.

> **Nota:** En desarrollo local (sin Docker) se usa SQLite por defecto; PostgreSQL es
> el motor de producción/Docker. El mismo código sirve para ambos (la diferencia es
> únicamente `DATABASE_URL`).
>
> **Nota:** El servicio OpenClaw ha sido eliminado. El agente IA está integrado directamente en el backend.

## Ejecución Local con Docker Compose

Antes de levantar los servicios hay que proporcionar los valores de configuración que el backend y el frontend esperan. Estos se editan en `docker-compose.yml` o bien en un fichero `.env` que sea cargado por Compose (ver la sección correspondiente en el propio `docker-compose.yml`).

### Variables de entorno a completar

En `docker-compose.yml` encontrarás un apartado `environment:` para cada servicio. Los campos más importantes son:

- `SECRET_KEY` (backend)
  - Firma las sesiones: quien la conoce puede entrar como cualquier persona. Se genera con `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
  - Con PostgreSQL, la API **no arranca** si está vacía, si es una de las publicadas en el repositorio o si tiene menos de 32 caracteres. Con SQLite solo avisa en el registro.
  - Cambiarla cierra todas las sesiones una vez. No afecta a nada más.
  - Antes de desplegar, se puede comprobar la clave en uso sin mostrarla. Tiene que decir `CORRECTA`:

    ```bash
    docker compose exec backend python -c "from app.utils.security import problema_de_clave; from app.config import settings; print(problema_de_clave(settings.secret_key) or 'CORRECTA')"
    ```
- `DATABASE_URL` (backend)
  - Cadena de conexión de la base de datos. En Docker/producción apunta a PostgreSQL:
    `postgresql+psycopg2://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:5432/${POSTGRES_DB}`.
    En desarrollo local (sin Docker) se deja en SQLite: `sqlite:///./data/piar.db`.
- `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` (servicio `postgres`)
  - Credenciales con las que se inicializa el contenedor PostgreSQL. Deben coincidir
    con las que aparecen en `DATABASE_URL`. **Usa una contraseña fuerte en producción.**
- `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` (backend)
  - Credenciales de OAuth2 para Google. El cliente sólo necesita el `GOOGLE_CLIENT_ID` al compilarse, por ello se pasa como `build-arg` al servicio `frontend` y se escribe en `.env.production` desde el Dockerfile.
  - `GOOGLE_REDIRECT_URI` debe coincidir con la URL registrada en la consola de Google (por ejemplo `http://localhost:3000/oauth-callback`).
- `SSO_ROBOTS_CLIENT_SECRET` / `SSO_ROBOTS_REDIRECT_URI` / `SSO_ROBOTS_LOGO_BASE_URL` (backend, opcionales)
  - Permiten entrar en Robots (torneos) con la cuenta de PiarApp. Sin las dos primeras, esa función no está disponible y lo demás no cambia. Contrato: [peticion-piarapp.md](especificaciones/peticion-piarapp.md).
  - El secreto se comparte con Robots fuera del repositorio y necesita al menos 32 caracteres: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
  - En producción, la dirección de vuelta es `https://robots.cerdosvoladores.org/api/auth/vuelta` y la de los logos, `https://app2.cerdosvoladores.org`.
  - Hay que desplegar el backend y la v2, y antes que Robots.
- `VITE_GOOGLE_CLIENT_ID` / `VITE_API_URL` (frontend build args)
  - Ajustes de compilación que establece Vite. En el `docker-compose.yml` se declaran bajo `build.args:` para que el `Dockerfile` pueda copiar el valor a un `.env.production` interno.
- `OPENAI_API_KEY` (backend)
  - Clave de API de OpenAI para el agente IA nativo. Sin esta variable el agente no podrá responder (pero el backend arranca igual).

> **Nota:** Si prefieres no hardcodear valores en el YAML puedes utilizar un fichero `.env` en la raíz del proyecto y referenciarlo con `env_file:` en Compose. De ese modo las mismas variables (por ejemplo `SECRET_KEY`, `GOOGLE_CLIENT_ID`, etc.) se heredan automáticamente a los contenedores.

1.  **Construir las imágenes e iniciar los contenedores:**

    ```bash
    git pull origin main
    docker compose down 
    docker compose build
    docker compose up -d
    ```

    Esto descargará las dependencias, compilará el frontend y levantará ambos servicios. El backend aplica automáticamente las migraciones de Alembic (`alembic upgrade head`) al arrancar, por lo que no hace falta ningún paso manual de migración.

2.  **Acceder a la aplicación:**

    -   Frontend: [http://localhost:3000](http://localhost:3000)
    -   API (directo): [http://localhost:8000/docs](http://localhost:8000/docs) (Swagger UI)

3.  **Ver logs:**

    ```bash
    docker compose logs -f
    ```

4.  **Detener los servicios:**

    ```bash
    docker compose down
    ```

## Migración de datos (SQLite → PostgreSQL)

Si vienes de un despliegue con SQLite y quieres conservar los datos al pasar a PostgreSQL:

1.  Levanta solo la base de datos: `docker compose up -d postgres`.
2.  Ejecuta la migración única (reutiliza el export/import lógico JSON y reinicia las
    secuencias de Postgres):

    ```bash
    cd backend
    DATABASE_URL="postgresql+psycopg2://piar:PASS@localhost:5432/piar" \
        python scripts/migrate_sqlite_to_postgres.py --source sqlite:///./data/piar.db
    ```

    El script aplica Alembic al destino, copia todas las tablas en orden de claves
    foráneas y valida los conteos (origen vs destino).
3.  Cambia `DATABASE_URL` (en el `.env` que usa Compose) a la URL de PostgreSQL y
    levanta el stack completo: `docker compose up -d`.

## Servidor FTP de las cámaras

Recibe las imágenes de las webcams del ranchito. Va en un proyecto de Compose propio, `ftp-camaras/`, y desplegar PiarApp no lo para. **Solo permite subir**, y viaja sin cifrar: las contraseñas son exclusivas de cada cámara.

**La primera vez**, en el servidor y desde la raíz del repositorio:

1.  Abrir los puertos TCP **21** y **50000-50019** en el cortafuegos del servidor y en el del proveedor, si lo hay. Docker abre los suyos aunque el cortafuegos `ufw` diga lo contrario.
2.  Crear las carpetas. El `10001` es el usuario del contenedor:

    ```bash
    sudo install -d -o 10001 -g 10001 -m 750 /srv/piarapp/camaras/entrada /srv/piarapp/ftp
    ```

3.  Reservar los puertos 50000-50019. Linux los usa también para conexiones salientes, y con uno solo ocupado **el FTP no arranca**, por ejemplo tras un reinicio:

    ```bash
    echo 'net.ipv4.ip_local_reserved_ports = 50000-50019' | sudo tee /etc/sysctl.d/60-piarapp-ftp.conf
    sudo sysctl -p /etc/sysctl.d/60-piarapp-ftp.conf
    ```

    Si `sysctl net.ipv4.ip_local_reserved_ports` ya daba otros puertos, inclúyelos también, separados por comas.

4.  Añadir al `.env` la dirección IP pública del servidor, no su nombre: `FTP_IP_PUBLICA=…`
5.  Dar de alta cada cámara. La contraseña se enseña **una sola vez**:

    ```bash
    docker compose --env-file .env -f ftp-camaras/docker-compose.yml build
    docker compose --env-file .env -f ftp-camaras/docker-compose.yml run --rm alta 1
    docker compose --env-file .env -f ftp-camaras/docker-compose.yml run --rm alta 2
    ```

6.  Arrancarlo:

    ```bash
    docker compose --env-file .env -f ftp-camaras/docker-compose.yml up -d --build
    ```

**En cada cámara:** servidor, puerto 21, FTP sin cifrar, modo pasivo, usuario `camara1` o `camara2`, su contraseña, carpeta `/1` o `/2` y una foto cada 60 segundos.

| Para | Orden |
|---|---|
| Crear la contraseña de una cámara | `docker compose --env-file .env -f ftp-camaras/docker-compose.yml run --rm alta 1` |
| Cambiarla, sin reiniciar | `docker compose --env-file .env -f ftp-camaras/docker-compose.yml run --rm alta 1 --cambiar` |
| Ver qué está llegando | `docker compose --env-file .env -f ftp-camaras/docker-compose.yml logs --tail 30 ftp` |
| Arrancarlo | `docker compose --env-file .env -f ftp-camaras/docker-compose.yml up -d` |
| Pararlo | `docker compose --env-file .env -f ftp-camaras/docker-compose.yml down` |

Salvo la de pararlo, PiarApp enseña estas órdenes a un superadministrador, con el número de cada cámara, en **Configuración → Campo → Cómo configurarla**. No las ejecuta.

| Variable de `.env` | Por defecto | Uso |
|---|---|---|
| `FTP_IP_PUBLICA` | Obligatoria | Dirección que se anuncia a las cámaras. El backend también la lee, para enseñarla en la ayuda: tras cambiarla, `docker compose up -d backend` |
| `FTP_MAX_ENTRADA_MB` | 500 | Imágenes pendientes por cámara. Al llenarse se rechazan las nuevas. **Si pruebas el FTP sin activar el archivo, 2048**: nadie las retira |
| `FTP_MIN_LIBRE_GB` | 5 | Con menos espacio libre en el disco no acepta nada |
| `CAMARAS_ENTRADA`, `FTP_CONFIG` | `/srv/piarapp/camaras/entrada`, `/srv/piarapp/ftp` | Carpetas del servidor |

## Archivo de las cámaras

PiarApp recoge cada 20 segundos lo que deja el servidor FTP, comprueba que es un JPEG y guarda una imagen por minuto en `archivo/<cámara>/AAAA/MM/DD/HHMM.jpg`, en UTC. **Sin configurar, PiarApp funciona como siempre.**

**La primera vez**, después de crear las carpetas del servidor FTP:

1.  Añadir al `.env`: `CAMARAS_CARPETA=/srv/piarapp/camaras`
2.  Desplegar el backend: `docker compose up -d --build backend`
3.  Asignar cada cámara a su club. Un superadministrador puede hacerlo en la versión 2, en **Configuración → Campo → Asignar a este club**. También desde el servidor, con el nombre corto del club, el de su dirección en PiarApp:

    ```bash
    docker compose exec backend python scripts/camaras.py alta 1 --club <nombre-corto> --nombre "Pista"
    ```

4.  Comprobar que llegan: `docker compose exec backend python scripts/camaras.py lista`

| Variable de `.env` | Por defecto | Uso |
|---|---|---|
| `CAMARAS_CARPETA` | Vacía: desactivado | Carpeta del servidor que contiene `entrada`. El backend la ve como `/camaras`, en `CAMARAS_DIR` |
| `CAMARAS_MAX_GB` | 10 | Espacio de todas las cámaras. Al 80 % avisa por correo a los superadministradores |
| `CAMARAS_LIMPIEZA_SIMULADA` | `true` | La limpieza diaria solo registra lo que borraría |

**La limpieza empieza en simulación.** Se hace a las 00:30 y deja todo lo de hoy y ayer, una imagen por hora hasta los 8 días y cinco al día hasta el año. Para activarla:

1.  Unos días después, revisar qué borraría, día a día: `docker compose exec backend python scripts/camaras.py simular-limpieza`
2.  Si es lo esperado, poner `CAMARAS_LIMPIEZA_SIMULADA=false` en el `.env` y ejecutar `docker compose up -d backend`.

> **El límite de espacio borra de verdad, también en simulación.** Al llegar a `CAMARAS_MAX_GB` elimina las imágenes más antiguas, salvo las de las últimas 24 horas. Con dos cámaras se acumulan unos 0,9 GB al día: hay unos 10 días para revisar la simulación.

### Origen de cada cámara

Cada cámara tiene un solo origen. El administrador del club lo elige en la versión 2, en **Configuración → Campo**, y se aplica en menos de un minuto. También se ve con `docker compose exec backend python scripts/camaras.py lista`:

| Origen | Qué se archiva |
|---|---|
| `ftp` | Lo que envía la cámara. Es el que tiene al darla de alta en el servidor |
| `http` | Lo que PiarApp recoge de su dirección, que hay que guardar antes |
| `desactivada` | Nada, y los socios no la ven. Sus fotos anteriores se conservan |

**Lo que llega por la otra vía se borra.** Lo que envía por FTP una cámara sin dar de alta se queda esperando.

> **Al actualizar a esta versión:** una cámara que envía por FTP y tiene además la recogida activa queda en `http`, y se deja de guardar lo que envía. Si no es lo que quieres, elige **FTP** en Configuración → Campo.

Para volver a una versión anterior, antes hay que deshacer el cambio en la base de datos: `docker compose exec backend alembic downgrade 7e4b2c9a6d13`.

### Recogida por URL

Para una cámara que no puede enviar por FTP: el contenedor del backend le pide una foto cada minuto. Es opcional.

1.  Generar la clave con la que se cifran las direcciones, que suelen llevar la contraseña de la cámara:

    ```bash
    docker compose exec backend python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    ```

2.  Añadirla al `.env` y ejecutar `docker compose up -d backend`.
3.  Desplegar la versión 2 del frontal, junto con el backend. En **Configuración → Campo**, elegir **HTTP** en la cámara, escribir la dirección de la foto, **Probar** y **Guardar y usar HTTP**. Desde ese momento no se guarda lo que esa cámara envíe por FTP.

| Variable de `.env` | Por defecto | Uso |
|---|---|---|
| `CAMARAS_CLAVE_CIFRADO` | Vacía: no se puede configurar | **Guárdala fuera del servidor.** Sin ella, las direcciones de un backup no se pueden leer y hay que volver a escribirlas |
| `CAMARAS_REDES_PERMITIDAS` | Vacía | Solo con VPN: la red de las cámaras, por ejemplo `10.8.0.0/24`. Varias, separadas por comas. **No pongas la red de Docker** |

La cámara tiene que ser accesible desde el servidor, con IP pública o por VPN. No se admiten direcciones internas, redirecciones ni certificados `https` no válidos. Con `http`, la clave de la cámara viaja sin cifrar.

### Animaciones y copias

**Animaciones.** PiarApp prepara con `ffmpeg` un vídeo del último día cada 50 minutos, y los del mes y el año después de la limpieza de las 00:30. El primer día solo existe el del día. Se guardan en `animaciones/<cámara>/` y cuentan para el límite de espacio. Si una falla, se sigue dando la anterior y el motivo queda en `docker compose logs backend`.

Las imágenes **no entran en los backups**; la ficha de cada cámara, sí. Para desactivarlo todo, vaciar `CAMARAS_CARPETA` y volver a levantar el backend. Las imágenes se quedan en su carpeta.

## Backups

Los backups del panel de administración (y los automáticos del scheduler) son un
**export lógico en JSON** (agnóstico al motor), no una copia del fichero `.db`. Se
guardan en `BACKUP_FOLDER` (`./data/backups` dentro del volumen `piar_data`) y la
restauración recarga los datos sin necesidad de reiniciar el servidor.

## Consideraciones de Producción

-   **Base de Datos:** PostgreSQL es el motor de producción (servicio `postgres`).
    Usa credenciales fuertes en `POSTGRES_PASSWORD` y haz copias de seguridad del
    volumen `piar_pgdata` (además de los backups lógicos JSON).
-   **Secretos:** No incluir `.env` con secretos reales en el control de versiones. Usar secretos gestionados o variables de entorno inyectadas.
-   **SSL/HTTPS:** Configurar un proxy inverso adicional (Nginx/Traefik) con certificados SSL (ej. Let's Encrypt) delante de los contenedores.

## Solución de Problemas

-   **El backend se reinicia sin parar y el registro dice `SECRET_KEY`:** la clave no es segura.
    Pon una propia en `.env` y repite `docker compose up -d`.
-   **Backend no arranca / espera a la BD:** Comprueba que el servicio `postgres` está
    `healthy` (`docker compose ps`) y que las credenciales de `DATABASE_URL` coinciden
    con `POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_DB`.
-   **Error de migraciones (Alembic):** Revisa los logs del backend (`docker compose logs -f backend`);
    el esquema se aplica con `alembic upgrade head` al arrancar.
-   **Frontend no carga:** Asegurar que el build se completó correctamente (`docker-compose build frontend`).
-   **API 404:** Verificar que Nginx está redirigiendo correctamente `/api/` al backend.
