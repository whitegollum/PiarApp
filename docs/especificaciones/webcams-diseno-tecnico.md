# Webcams del ranchito: diseño técnico

> **Fecha:** 2026-12-30 · **Estado:** en construcción, aprobado el 2026-12-30 · **Requisitos:** [webcams-requisitos.md](webcams-requisitos.md) (`CAM-1` a `CAM-41`)

## Resumen

- Un **servidor FTP propio en Python** recibe las imágenes. **Solo permite subir**: no se puede descargar, listar ni navegar. La carpeta, 1 o 2, dice de qué cámara es la imagen.
- Funciona en su propio contenedor, separado de PiarApp. Solo tiene acceso a la carpeta de entrada.
- Como **segunda vía**, PiarApp descarga cada minuto la imagen de una URL que configura el administrador del club.
- PiarApp comprueba cada imagen, venga de donde venga, la archiva y prepara las animaciones.
- Un **único endpoint nuevo** da a los socios la imagen más reciente o la animación del último día, del mes o del año.
- Una tarea diaria aplica la limpieza acordada: un día completo, 7 días a una por hora y 5 al día hasta el año.

El servidor, la recogida, la limpieza y las animaciones se han probado con prototipos que no están en el repositorio (ver [Qué se ha probado](#qué-se-ha-probado)). **No se ha probado con las cámaras, ni en Docker, ni en el VPS.**

## Piezas

```
Ranchito             VPS
                     ┌─ piar_ftp (proyecto Compose propio) ─┐
Cámara ──FTP───────► │ servidor.py: solo subir              │
                     └──────────────┬───────────────────────┘
                                    ▼
                     /srv/piarapp/camaras/entrada/1/ y entrada/2/
                                    │
                     ┌─ piar_backend ┴──────────────────────┐
                     │ cada minuto: recogida por URL ◄──────┼─── cámara con URL
                     │ cada 20 s: valida y archiva          │
                     │ cada hora: espacio, animación día    │
                     │ cada día, 00:30: limpieza, mes y año │
                     │ endpoint con sesión ─────────────────┼──► socios
                     └──────────────┬───────────────────────┘
                                    ▼
                     /srv/piarapp/camaras/archivo/1/AAAA/MM/DD/HHMM.jpg
                     /srv/piarapp/camaras/animaciones/1/{dia,mes,anio}.mp4
```

| Pieza | Dónde | Qué hace |
|---|---|---|
| Servidor FTP | `ftp-camaras/` (nuevo) | Recibe y deja en la entrada |
| Archivado y limpieza | `backend/app/services/camaras_service.py` (nuevo) | Valida, archiva, aligera y borra |
| Recogida por URL | `backend/app/services/recogida_service.py` (nuevo) | Descarga la imagen con sus protecciones |
| Tareas | `scheduler_service.py` | Recogida, archivado, control horario y limpieza diaria |
| Animaciones | `backend/app/services/animaciones_service.py` (nuevo) | Crea los vídeos con `ffmpeg` |
| Ficha de cámara | `backend/app/models/camara.py` (nuevo) y una migración | Número, club y nombre |
| API | `backend/app/routes/camaras.py` (nuevo) | El endpoint de consulta y la configuración de la recogida |
| Pantalla | `frontend-v2/src/pages/Config.tsx`, pestaña del campo | URL, activar, probar y último resultado |

Las carpetas están en el mismo disco, y mover una imagen de la entrada al archivo es instantáneo. Se usan carpetas del servidor y no volúmenes de Docker para que el FTP monte **solo la entrada** y el backend las monte todas.

## Servidor FTP

Se usa `pyftpdlib` 2.2.0, que resuelve el protocolo. Escribir el protocolo desde cero no aportaría nada. `servidor.py` añade solo nuestras reglas.

### Solo subir

Hay una **lista cerrada de órdenes permitidas**. Cualquier otra se rechaza, también las que la biblioteca añada en el futuro.

| Orden | Respuesta |
|---|---|
| Acceso y conexión: `USER`, `PASS`, `QUIT`, `NOOP`, `SYST`, `FEAT`, `OPTS`, `MODE`, `STRU`, `ALLO`, `ABOR`, `PASV`, `EPSV` | Normal |
| `AUTH`, `PBSZ`, `PROT` (cifrado) | Rechazada: solo se usa FTP (`CAM-34`) |
| **`STOR`** (subir) | Guarda la imagen si va a la carpeta de esa cámara. **Se ignoran el nombre y las subcarpetas** |
| `TYPE` | Contesta que sí, pero siempre recibe en binario. En modo texto, la imagen podría estropearse |
| `CWD`, `CDUP`, `MKD`, `PWD` (carpetas) | **Contesta que sí sin tocar el disco.** Solo anota en qué carpeta dice estar la cámara. No revela qué hay ni si existe |
| `RETR`, `REST`, `SIZE`, `MDTM` (descargar, consultar) | Rechazada |
| `LIST`, `NLST`, `MLSD`, `MLST`, `STAT` (listar) | Rechazada |
| `DELE`, `RMD`, `RNFR`, `RNTO`, `APPE`, `STOU`, `SITE`, `MFMT` (borrar, renombrar, modificar) | Rechazada |
| `PORT`, `EPRT` (modo activo) | Rechazada: permitiría usar el servidor para conectar con terceros |

Hay una segunda barrera: en la biblioteca, el usuario solo tiene permiso de escritura. Y una tercera: el contenedor no ve el histórico. Aunque alguien tomara el control del servidor FTP, solo encontraría las imágenes que esperan en la entrada.

### Carpetas 1 y 2

La primera carpeta de la ruta decide la cámara. Vale de cualquiera de estas formas:

| La cámara hace | Resultado |
|---|---|
| Sube `/1/foto.jpg` | Cámara 1 |
| Entra en `1` y sube `foto.jpg` | Cámara 1 |
| Entra en `1/2026/12` y sube `foto.jpg` | Cámara 1 |
| Sube sin carpeta, a otra carpeta o a la de la otra cámara | Rechazada con el error 550 |

Cada cámara tiene su usuario, `camara1` o `camara2`, y solo puede subir a su carpeta. Con un usuario común, una cámara mal configurada bloquearía también a la otra, y un error de carpeta mezclaría las imágenes sin que nadie se enterase.

### Cómo se guarda una subida

1. Se escribe como `<hora UTC>-<aleatorio>.parcial` en la carpeta de esa cámara. La hora es la del inicio de la subida.
2. Al terminar, se renombra a `.jpg`. PiarApp solo mira los `.jpg`.
3. Si se pasa de 5 MB, se corta y se borra. Los `.parcial` abandonados se borran al arrancar.

**Una subida cortada puede parecer completa.** En FTP, el fin del archivo es el cierre de la conexión, y el prototipo ha dado por buenas imágenes a medias. Por eso la comprobación definitiva la hace PiarApp al abrir la imagen entera.

### Usuarios y límites

- Los usuarios están en `camaras.json`, en el VPS y fuera del repositorio, con la contraseña resumida con `scrypt`. Un script, `nueva_camara.py`, la genera al azar y la enseña una sola vez. Se ejecuta en un contenedor aparte y sin red (`run --rm alta 1`), y los cambios valen sin reiniciar el servidor.
- El servidor FTP **no consulta a PiarApp ni a la base de datos**. Sigue recibiendo aunque estén parados.

| Límite | Valor | Para qué |
|---|---|---|
| Tamaño de una imagen | 5 MB | `CAM-18` |
| Entrada pendiente por cámara | 500 MB | Unas 29 horas de PiarApp parado, con imágenes de 300 KB. Después se rechazan las nuevas, y también con 10.000 archivos pendientes |
| Espacio libre mínimo en el VPS | 5 GB | Por debajo no se acepta nada: protege la base de datos |
| Contraseñas erróneas | 5 seguidas, 15 minutos de bloqueo | Se bloquea la pareja **dirección y usuario**. El fallo de una cámara no deja fuera a la otra (`CAM-19`) |
| Conexiones | 64 en total, 8 por dirección | Abusos |
| Inactividad | 120 segundos | Conexiones colgadas por la red móvil |

### Contenedor

- Proyecto Compose `piarapp-ftp`, en `ftp-camaras/docker-compose.yml`. Desplegar PiarApp no lo para (`CAM-5`).
- Red propia, sin conexión con `piar-network`: no alcanza PostgreSQL ni la API.
- Usuario sin privilegios, sistema de archivos de solo lectura salvo la entrada, y memoria limitada.
- Puertos publicados: 21 y 50000-50019. En modo pasivo hay que anunciar la dirección pública del VPS, que va en la variable `FTP_IP_PUBLICA`. Los puertos pasivos se reservan en el VPS (`ip_local_reserved_ports`): Linux también los usa para conexiones salientes, y con uno ocupado el contenedor no arranca.

## Recogida por URL

Tarea cada minuto. Para cada cámara con la recogida activa, en paralelo, para que una lenta no retrase a la otra:

1. **Descifra la URL** y resuelve el nombre del servidor.
2. **Comprueba la dirección** y se conecta exactamente a la que ha comprobado, sin volver a resolver el nombre.
3. **Descarga** la imagen, y la corta si pasa de 5 MB.
4. La deja en `camaras/recogida/<cámara>/`, primero como `.parcial` y al terminar como `.jpg`, con la hora UTC en el nombre. Es una carpeta que el contenedor del FTP no ve.
5. Anota el resultado del intento en la ficha de la cámara.

Desde ahí la procesa el mismo archivado que las del FTP. Si las dos vías traen imagen del mismo minuto, se queda la primera (`CAM-6`).

| Protección | Cómo |
|---|---|
| Direcciones internas (`CAM-40`) | Solo se aceptan direcciones públicas. Se rechazan las locales, privadas y de operador, y un nombre que tenga alguna de ellas |
| VPN | Su red se autoriza en `CAMARAS_REDES_PERMITIDAS`, en el VPS |
| Redirecciones y *proxy* | No se siguen ni se usan |
| Protocolo | Solo `http` y `https`. En `https`, el certificado debe ser válido |
| Tiempo | 5 segundos sin respuesta o 20 en total. No se reintenta hasta el minuto siguiente |
| Claves (`CAM-38`) | En la URL como parámetros, o como `usuario:clave@`. Según lo que pida la cámara, se usa autenticación básica o *digest* |
| Registro (`CAM-39`) | `httpx` escribe la URL completa en su registro informativo: hay que silenciarlo. Solo se anotan la cámara, el tipo de fallo y los cambios de estado, no cada minuto |

La URL se cifra con `Fernet`, de la biblioteca `cryptography`, que ya se instala con el backend. La clave va en `CAMARAS_CLAVE_CIFRADO`. En la copia de seguridad la URL sale cifrada: para restaurarla hace falta la misma clave.

## Archivado

Tarea cada 20 segundos, sin solaparse consigo misma. Para cada `.jpg` recibido por FTP o recogido por URL, por orden de llegada:

1. **Comprueba** que es un JPEG de verdad, abriéndolo entero con Pillow, y que no supera los 40 megapíxeles. Si no, lo borra y lo registra.
2. **Calcula su sitio** con la hora de llegada: `<cámara>/AAAA/MM/DD/HHMM.jpg`, en UTC.
3. Si ese minuto ya tiene imagen, **descarta la nueva** (`CAM-6`). Si no, la mueve.
4. Actualiza `ultima_imagen_en` en la ficha de la cámara. Con ese dato se localiza la última imagen sin recorrer carpetas (`CAM-9`).

Si PiarApp ha estado parado, al volver procesa lo pendiente del FTP con su hora correcta. Los minutos de recogida por URL se pierden.

Algún minuto quedará vacío aunque todo funcione: si la cámara tarda 61 segundos entre fotos, cada hora se salta uno. Por eso la prueba de aceptación mide las imágenes enviadas que se archivan, no los minutos cubiertos.

## Limpieza

Tarea diaria a las **00:30**, en la hora del club (`zona_horaria`). Cuenta días naturales:

| Antigüedad del día | Qué queda |
|---|---|
| Hoy y ayer | Todo. Así siempre hay al menos 24 horas completas |
| De 2 a 8 días | La primera imagen de cada hora |
| De 9 a 365 días | Las más próximas a las 9, 11, 13, 15 y 17 h, elegidas entre las de cada hora y con un margen de una hora. En caso de empate, la posterior |
| Más de 365 días | Nada |

- **Decide una función pura:** recibe la lista de horas y la fecha de hoy, y devuelve cuáles se quedan. Así se puede probar con un año entero sin tocar archivos.
- **Da igual que falle un día.** El resultado depende solo de la antigüedad: repetirla o saltarse días lleva al mismo sitio (`CAM-13`).
- **Solo borra archivos con el nombre esperado**, dentro del archivo de las cámaras.
- **Tiene modo simulación**, que registra lo que borraría. Se usa en la primera pasada real, porque borrar no se puede deshacer.

**Límite de espacio** (`CAM-14`), cada hora: suma entrada, recogida, archivo y animaciones. Si quedan menos de 5 GB libres en el VPS, la recogida se detiene, igual que el FTP. Al 80 % de 10 GB, avisa por correo a los superadministradores. Al llegar al máximo, borra lo más antiguo hasta bajar de él, sin tocar las últimas 24 horas; **también con la limpieza en simulación**, porque protege el disco. Si PiarApp está parado, la entrada puede añadir como mucho 1 GB antes de que el FTP deje de aceptar.

## Animaciones

Vídeos **MP4 (H.264)**, de 1280 píxeles de ancho y sin sonido. Los crea `ffmpeg`, que se añade a la imagen del backend.

| Vista | Imágenes | Velocidad | Se rehace |
|---|---|---|---|
| `dia` | Todas las de las últimas 24 horas | 24 por segundo | Cada 50 minutos, para que con lo que tarda en crearse no pase de una hora de retraso (`CAM-32`) |
| `mes` | 5 al día, últimos 30 días | 12 por segundo | Cada día, tras la limpieza |
| `anio` | 5 al día, últimos 365 días | 24 por segundo | Cada día, tras la limpieza |

- **Las 5 del día las elige la misma función de la limpieza.** Así, los últimos 8 días, que conservan más imágenes, no van más despacio que el resto.
- **Se crean de una en una**, con un solo hilo y prioridad baja, para no frenar PiarApp.
- **Se escribe en un archivo temporal y se cambia al terminar.** Si falla, se sigue dando la anterior y se registra el error.
- Las imágenes se pasan a `ffmpeg` en orden, sin copias intermedias en el disco.
- Si no hay imágenes nuevas desde la última vez, no se rehace la del día. Si en las últimas 24 horas no hay ninguna, se retira y el endpoint lo dice (`CAM-33`).

## Base de datos

Tabla `camaras`, con una fila por cámara y ninguna por imagen:

| Campo | Uso |
|---|---|
| `id`, `club_id`, `nombre` | Identificación |
| `numero` | Único: 1 o 2. Es la carpeta del FTP y la del archivo |
| `origen` | `desactivada`, `ftp` o `http`. Sustituye a `activa` y `recogida_activa`: ver [webcams-origen-diseno-tecnico.md](webcams-origen-diseno-tecnico.md) |
| `ultima_imagen_en` | Última imagen válida, en UTC y con zona |
| `url_recogida` | URL de recogida, cifrada. Vacía si no se usa |
| `recogida_intento_en`, `recogida_error` | Hora y resultado del último intento, sin la URL |
| `created_at`, `updated_at` | Fechas de creación y cambio |

Hay que añadir el modelo a la lista de `data_transfer.py`, para que la ficha entre en la copia de seguridad. Las imágenes y animaciones no entran (`CAM-16`). Las contraseñas del FTP tampoco: están en `camaras.json`.

## API

### Consulta

**Un solo endpoint**, y es la única forma de obtener las imágenes (`CAM-23`, `CAM-30`):

`GET /api/clubes/{club_id}/camaras/{numero}/imagen?vista=reciente`

| `vista` | Devuelve |
|---|---|
| `reciente` (por defecto) | La última imagen, `image/jpeg`, con su hora en la cabecera `Last-Modified` |
| `dia` | Animación de las últimas 24 horas, `video/mp4` |
| `mes` | Animación de los últimos 30 días, `video/mp4` |
| `anio` | Animación de los últimos 365 días, `video/mp4` |

| Situación | Respuesta |
|---|---|
| Sin sesión | 401 |
| No es miembro activo del club | 403 |
| La cámara no existe, está desactivada o es de otro club | 404 |
| Aún no hay imágenes o animación | 404, con un mensaje que lo explica |
| `numero` o `vista` no válidos | 422 |

- Los permisos los comprueba `requiere_miembro`, como en el resto de rutas de club.
- `vista` es una lista cerrada y `numero` un entero. Nunca se construye una ruta con texto que mande el usuario.
- Se responde con `Cache-Control: private, no-store`, también en los vídeos: si se guardaran, el navegador se los daría a otra cuenta que entrara después.
- La sesión va en una cabecera, que las etiquetas `<img>` y `<video>` no pueden enviar. El frontal descarga el archivo con `api.blob`, que ya existe en la versión 2.
- Nada de esto se sirve desde `/uploads`, que es público.

### Configurar la recogida

*Sustituido por el [diseño de `ORI`](webcams-origen-diseno-tecnico.md#api): la ruta `PUT …/recogida` ya no existe, y la lista tiene otra forma.*

Solo para administradores del club, con `requiere_admin`. Ninguna de estas rutas devuelve imágenes ni la URL completa:

| Ruta | Qué hace |
|---|---|
| `GET /api/clubes/{club_id}/camaras` | Cámaras del club: número, nombre, si hay URL, su servidor, si está activa y el último resultado |
| `PUT /api/clubes/{club_id}/camaras/{numero}/recogida` | Guarda la URL y si está activa. Sin URL en la petición, conserva la que había; vacía, la borra y para la recogida |
| `POST /api/clubes/{club_id}/camaras/{numero}/recogida/probar` | Prueba la URL recibida, o la guardada si no se envía. Devuelve si es válida, el tamaño de la imagen o un motivo que se entienda |

Errores: 401 sin sesión, 403 si no es administrador, 404 si la cámara es de otro club, 422 si la dirección no es `http` o `https`, y 400 si falta la clave de cifrado en el servidor.

## Pantallas

*Sustituido por el [diseño de `ORI`](webcams-origen-diseno-tecnico.md#pantallas): el interruptor pasa a ser un selector de origen.*

En la versión 2, **Configuración → pestaña del campo**, un bloque por cámara: URL, interruptor de recogida, botón **Probar** y resultado del último intento. Si ya hay URL, se enseña solo el servidor y la opción de cambiarla. Se avisa de que usar también el FTP en esa cámara gasta el doble de datos.

El campo actual «Dirección de la cámara» es el vídeo en directo y no cambia. Para no confundirlos, el bloque nuevo se llama «Recogida de imágenes».

Las pantallas para ver las cámaras no forman parte de este diseño.

## Configuración

| Variable | Dónde | Valor inicial |
|---|---|---|
| `CAMARAS_DIR` | Backend | Vacía: las tareas no se programan y PiarApp funciona como hoy (`CAM-28`) |
| `CAMARAS_MAX_GB` | Backend | 10 |
| `CAMARAS_LIMPIEZA_SIMULADA` | Backend | Sí, hasta revisar la primera pasada |
| `CAMARAS_CLAVE_CIFRADO` | Backend | Vacía: no se puede configurar la recogida |
| `CAMARAS_REDES_PERMITIDAS` | Backend | Vacía. Solo si hay VPN |
| `FTP_IP_PUBLICA` | FTP | Dirección del VPS |
| `FTP_MIN_LIBRE_GB` | FTP | 5 |
| `FTP_MAX_ENTRADA_MB` | FTP | 500. Para la prueba de 48 horas, 2048 |

## Constitución

| Regla | Cómo se cumple |
|---|---|
| `DAT-1`, `DAT-9`, `DAT-10` | La tabla se crea con Alembic, las horas van en UTC con zona y lleva fechas de creación y cambio |
| `API-5`, `API-6`, `API-8` | Códigos y mensajes de la tabla de errores |
| `API-4` | El endpoint devuelve un archivo y no tiene `response_model`. Se declaran los dos tipos de contenido en OpenAPI |
| `SEG-1` | Las contraseñas del FTP están en el VPS, fuera del repositorio |
| `SEG-14` | La URL de recogida, que puede llevar clave, se guarda cifrada y no se devuelve |
| `WEB-1` | La pantalla usa `lib/api.ts` |
| `SEG-13` | Se comprueban tamaño y contenido, y el nombre lo pone el servidor |
| `SEG-16` | El contenedor del FTP funciona sin privilegios. El del backend sigue como hoy |

## Qué se ha probado

Prototipos en Windows con Python 3.12, `pyftpdlib` 2.2.0 y dos clientes: `ftplib` de Python y `curl`.

| Prueba | Resultado |
|---|---|
| Subir por FTP | Correcto, la imagen llega idéntica |
| Carpeta 1 o 2, directa, entrando antes o con subcarpetas | Correcto |
| Sin carpeta, en la 3, en la de la otra cámara o saliendo con `../` | Rechazado |
| Repetir el mismo nombre | No pisa la anterior |
| Descargar, listar, consultar, renombrar, borrar, modo activo y cifrado | Todo rechazado |
| Imagen de más de 5 MB | Cortada y borrada |
| Subida cortada a medias | El FTP la acepta, la comprobación de PiarApp la detecta |
| Contraseña errónea repetida | Bloquea esa cámara. La otra entra desde la misma dirección |
| Acceso anónimo y entrada llena | Rechazados |
| Limpieza de 13 meses, a una imagen por minuto | Quedan 3.393 por cámara, más los 30 minutos de hoy: lo calculado en los requisitos |
| Limpieza repetida, cada 3 días y cada 10, con huecos | Mismo resultado que a diario |
| Días de cambio de hora | 23 y 25 imágenes por hora, y las 5 del día en su sitio |
| Recoger por URL sin clave, con clave en parámetros, básica y *digest* | Correcto |
| URL a direcciones internas: 10 formas distintas, y un nombre con una dirección pública y otra interna | Rechazadas, sin que llegue ninguna petición |
| Redirección, más de 5 MB, envío a goteo, cámara que no contesta, `rtsp://` y certificado de otro nombre | Rechazados, con su motivo |
| Crear las animaciones, con 1 hilo y fotos simuladas de 5 megapíxeles y 690 KB | Día: 17 segundos de cálculo. Mes: 2. Año: 22 |

Esos tiempos son de este ordenador; el VPS puede tardar bastante más. El tamaño de los vídeos **no se conoce**: las fotos simuladas se comprimen mucho mejor que las reales. Se medirá con las de la prueba de 48 horas.

**Falta por probar:** las cámaras reales, la recogida a través de la red móvil, Docker (la dirección de origen y el modo pasivo), el límite de conexiones y la inactividad, y el consumo de datos.

## Orden de construcción

Cada paso es una rama y un PR, con sus pruebas:

| Paso | Qué se entrega | Cubre | Estado |
|---|---|---|---|
| 1 | **Servidor FTP** con su contenedor y sus pruebas, en la integración continua | `CAM-1` a `CAM-5`, `CAM-17`, `CAM-19`, `CAM-21`, `CAM-22`, `CAM-34` | Hecho, integrado en `main` ([PR 11](https://github.com/whitegollum/PiarApp/pull/11)) |
| 2 | **Prueba de 48 horas** en el VPS con las dos cámaras. No hay código nuevo. Con el límite de entrada en 2 GB por cámara, porque aún no hay archivado | `CAM-24`, `CAM-29` | Aplazado. Puede hacerse ya con el archivo en marcha |
| 3 | **Ficha, archivado, limpieza y límite de espacio**, con la limpieza en simulación | `CAM-6` a `CAM-16`, `CAM-18`, `CAM-28` | Hecho, integrado en `main` ([PR 12](https://github.com/whitegollum/PiarApp/pull/12)). Desplegado |
| 4 | **Animaciones y endpoint**, y corrección de `FUNCTIONAL_SPECS.md`, que dice que no se guardan imágenes | `CAM-23`, `CAM-25`, `CAM-30` a `CAM-33` | Hecho, integrado en `main` ([PR 13](https://github.com/whitegollum/PiarApp/pull/13)). Desplegado |
| 5 | **Recogida por URL**: configuración, prueba, tarea y pantalla en la versión 2 | `CAM-35` a `CAM-41` | Hecho, integrado en `main` ([PR 15](https://github.com/whitegollum/PiarApp/pull/15)). Sin desplegar |

- **La limpieza se activa a los pocos días del paso 3**, tras revisar la simulación: sin ella se acumulan 0,9 GB diarios.
- `CAM-27` (P2), el alta de cámaras desde PiarApp, queda para más adelante. `CAM-20` y `CAM-26` están retirados.

**Para volver atrás:** vaciar `CAMARAS_DIR` y parar el contenedor del FTP. La recogida se para también desde su pantalla. PiarApp queda como hoy.

## Lo que necesito de ti

- **Del router:** operador, descarga incluida y si admite 4G.
- **Para la recogida:** la URL de la foto de cada cámara y una forma de llegar a ella desde el VPS (IP pública o VPN).
- **En el VPS:** abrir los puertos 21 y 50000-50019, y crear `ftp.cerdosvoladores.org`.
- **En las cámaras:** servidor, usuario, contraseña, carpeta 1 o 2, modo pasivo e intervalo de 60 segundos. En la Reolink, además, desactivar el seguimiento de personas.
