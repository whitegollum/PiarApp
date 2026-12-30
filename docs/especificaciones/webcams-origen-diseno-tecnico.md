# Origen de cada webcam: diseño técnico

> **Fecha:** 2026-12-30 · **Estado:** aprobado el 2026-12-30 · **Requisitos:** [webcams-origen-requisitos.md](webcams-origen-requisitos.md) (`ORI-1` a `ORI-18`)

## Resumen

- Un solo campo, `origen`, sustituye a los dos de hoy (`activa` y `recogida_activa`). Así es imposible que FTP y HTTP estén activos a la vez, y la base de datos lo garantiza.
- La tarea que ya archiva cada 20 segundos toma solo las fotos del origen elegido y borra las que lleguen por la otra vía.
- En Configuración → Campo, cada cámara tiene un selector **Desactivada / FTP / HTTP**. Un superadministrador puede asignar ahí un número libre.
- El servidor FTP no cambia. Una ventana de ayuda da los comandos para crear la contraseña de cada cámara en el VPS.
- Son dos pasos, cada uno en su PR.

## Piezas

| Pieza | Dónde | Qué hace |
|---|---|---|
| Ficha | `backend/app/models/camara.py` y una migración (nueva) | Campo `origen` |
| Archivado | `backend/app/services/camaras_service.py` | Archiva el origen elegido y descarta lo demás |
| Recogida y animaciones | `recogida_service.py`, `animaciones_service.py` | Filtran por `origen` |
| Configuración | `backend/app/services/camaras_config_service.py` (nuevo) | Listar, asignar y editar. Recibe `dar_de_alta` y `configurar`, que hoy están en otros servicios |
| Copias | `backend/app/services/data_transfer.py` | Traduce las copias antiguas al restaurarlas |
| API | `backend/app/routes/camaras.py`, `schemas/camara.py` | Rutas de abajo |
| Órdenes del VPS | `backend/scripts/camaras.py` | `alta` acepta `--origen`, `ftp` (por defecto) o `desactivada`, y `lista` lo enseña. HTTP se elige en PiarApp, porque necesita la dirección |
| Pantalla | `frontend-v2/src/components/CamarasClub.tsx` (sustituye a `Recogida.tsx`) | Selector, dirección HTTP, datos del FTP y asignación |
| Ayuda del FTP | `frontend-v2/src/components/AyudaFtp.tsx` (nuevo) | Datos para la cámara y comandos del servidor |
| Reglas de la pantalla | `frontend-v2/src/lib/camaras.ts` (nuevo) y sus pruebas | Textos de estado y de confirmación, y comandos de cada cámara |

`camaras_service.py` está cerca de las 400 líneas (`ARQ-6`): por eso la configuración va en su propio archivo.

## Base de datos

| Campo de `camaras` | Cambio |
|---|---|
| `origen` | Nuevo, texto, obligatorio: `desactivada`, `ftp` o `http`. Valor inicial, `ftp` |
| `activa`, `recogida_activa` | Se eliminan |
| Los demás | Igual. `url_recogida` se conserva aunque el origen no sea HTTP (`ORI-5`) |

Dos restricciones en la propia tabla: solo esos tres valores, y `http` exige una dirección guardada (`ORI-1`, `ORI-4`).

**Migración** (`ORI-15`): `desactivada` si `activa` era falso; `http` si la recogida estaba activa y había dirección; `ftp` en el resto. La vuelta atrás recupera los dos campos. Solo se pierde si una cámara **desactivada** tenía además la recogida activa: vuelve parada.

**Copias de seguridad.** Una copia anterior no trae `origen`. Sin hacer nada, al restaurarla todas las cámaras quedarían en `ftp`, y **una desactivada volvería a verse**. `data_transfer.py` calculará el valor con la misma regla que la migración.

## Archivado

En cada pasada, cada 20 segundos, para cada cámara asignada a un club:

| Origen | `entrada/<n>` (FTP) | `recogida/<n>` (HTTP) |
|---|---|---|
| `ftp` | Se archiva | Se borra |
| `http` | Se borra | Se archiva |
| `desactivada` | Se borra | Se borra |

- **Solo se borran los `.jpg` terminados.** Los que están llegando se borran en la pasada siguiente. El registro anota cuántos, sin repetirlo en cada pasada: solo cuando empieza a descartar.
- **Un número sin club no se toca.** Sus fotos esperan, como hoy, para poder archivarlas al asignarlo (`ORI-11`). El FTP deja de aceptarlas al llegar a su límite de 500 MB.
- **Cambio con una foto en camino.** Si se cambia a FTP mientras se descarga una por HTTP, esa foto cae en `recogida/` y se borra. Al cambiar de origen se puede perder una foto, como mucho, de los últimos 20 segundos. Si PiarApp ha estado parado, también las que esperaban sin archivar.
- **El histórico no se toca** al cambiar ni al desactivar (`ORI-8`). La limpieza diaria y el control de espacio ya cuentan todas las cámaras, también las desactivadas.
- **Vídeos de una cámara reactivada:** se ve el que había, con su fecha, hasta que se rehace. El del día tarda hasta 50 minutos; los del mes y el año, hasta las 00:30.

## API

| Ruta | Quién puede | Qué hace |
|---|---|---|
| `GET /api/clubes/{club_id}/camaras` | Administrador del club | `{ahora, zona_horaria, camaras, libres}`. Incluye las desactivadas |
| `PUT /api/clubes/{club_id}/camaras/{numero}` (nueva) | Administrador del club | Cambia `nombre`, `origen` o `url`, los que se envíen, en una sola operación |
| `POST /api/clubes/{club_id}/camaras` (nueva) | **Superadministrador** | Asigna un número libre: `{numero, nombre, origen, url?}`. Devuelve 201 |
| `POST /api/clubes/{club_id}/camaras/{numero}/recogida/probar` | Administrador del club | Como hoy, y también con la cámara desactivada |
| `PUT /api/clubes/{club_id}/camaras/{numero}/recogida` | — | Se retira en el paso 2 |

- **Cada cámara** trae `numero`, `nombre`, `origen`, `ultima_imagen_en`, `servidor` (solo el nombre), `tiene_url`, `recogida_intento_en`, `recogida_error`, y `ftp` con servidor, puerto, usuario y carpeta. Nunca la dirección completa ni la contraseña.
- **`libres`** son los números sin club, con sus datos `ftp` y cuántas fotos tienen esperando. Va vacía para quien no es superadministrador (`ORI-12`).
- **`ahora`** es la hora del servidor: el reloj del móvil puede ir mal. **`zona_horaria`**, añadida al construir, es la del club: sin ella, la pantalla no puede dar la hora de la última foto como la de los socios.
- **Los errores 422 ya no repiten lo recibido,** en toda la API. Si faltaba un campo, la respuesta incluía el cuerpo entero, con la dirección y su clave.
- **Las consultas de los socios no cambian**: dejan de incluir la cámara en cuanto se desactiva (`ORI-7`).

| Caso | Respuesta |
|---|---|
| Sin sesión · socio, o administrador al asignar | 401 · 403 |
| Cámara de otro club, o número sin asignar | 404 |
| `http` sin dirección guardada ni enviada | 400, y no cambia nada |
| Quitar la dirección con origen `http` | 400 |
| Dirección no admitida, u origen desconocido | 422, sin repetir la dirección |
| Número ya asignado, también si dos personas lo asignan a la vez | 409 |
| El número tiene fotos **ya archivadas** de otro club anterior | 400. Se resuelve en el VPS con `--conservar-imagenes`, como hoy |

## Pantallas

Solo cambia la versión 2, en Configuración → Campo. Cada cámara:

1. **Nombre**, que se puede cambiar, y **última foto**: «Hace 1 minuto», «Sin fotos nuevas desde las 16:52» o «Todavía no ha llegado ninguna». Usa las reglas de `lib/webcams.ts`, con el mismo límite de 10 minutos.
2. **Selector** Desactivada / FTP / HTTP, con el componente `Seg`.
3. Debajo, según el origen:
   - **FTP:** usuario `camara1`, carpeta `/1` y un botón **Cómo configurarla**, que abre la ayuda.
   - **HTTP:** la dirección, con Probar, Cambiar y el resultado del último intento.
   - **Desactivada:** que los socios no la ven y que sus fotos se conservan. Si queda una dirección guardada, se puede quitar.

**Al elegir:**

- **HTTP sin dirección guardada** abre el campo y no cambia nada hasta pulsar **Guardar y usar HTTP**. Con dirección guardada, solo pide confirmación.
- **Toda confirmación** dice qué pasa: qué vía deja de guardarse, que las fotos anteriores se conservan y, si se deja el FTP, que conviene apagar el envío en la cámara para no gastar datos.
- **Si falla,** el selector vuelve a lo que hay guardado y el error se ve en el formulario.

**Número libre:** solo para superadministradores, con «Cámara 2, sin asignar. Hay 214 fotos esperando» y un botón **Asignar a este club**, que pide nombre y origen. Si se elige otro origen que FTP, avisa de que esas fotos se borrarán.

**Ventana de ayuda del FTP** (`ORI-17`, `ORI-18`), con el componente `Hoja`. También se abre desde un número libre, porque la contraseña se puede crear antes de asignarlo. Dos partes:

1. **En la cámara**, para cualquier administrador: servidor, puerto 21, FTP sin cifrar, modo pasivo, usuario, carpeta y una foto cada 60 segundos. A quien no es superadministrador se le dice que pida a uno la contraseña.
2. **En el servidor**, solo para superadministradores. Empieza por «Entra en el servidor por SSH y ve a la carpeta de PiarApp». Cada comando va con lo que hace y un botón **Copiar**:

| Para | Comando, con el número de la cámara ya puesto |
|---|---|
| Crear la contraseña. Se ve una sola vez | `docker compose --env-file .env -f ftp-camaras/docker-compose.yml run --rm alta 2` |
| Cambiarla. La anterior deja de valer | El mismo, con `--cambiar` al final |
| Ver qué está llegando | `docker compose --env-file .env -f ftp-camaras/docker-compose.yml logs --tail 30 ftp` |
| Arrancar el servidor FTP, si está parado | `docker compose --env-file .env -f ftp-camaras/docker-compose.yml up -d` |

- **PiarApp no sabe si la contraseña ya existe.** La ayuda lo explica: si el primer comando responde que ya existe, hay que usar el de cambiarla.
- **Los comandos los monta una función de `lib/camaras.ts`** a partir del número, que solo puede ser 1 o 2. Una prueba comprueba que coinciden con los de `docs/DEPLOYMENT.md`, para que no se queden antiguos.
- **Si no se puede copiar,** el comando se puede seleccionar a mano, y se avisa.

**Estados:** cargando, error con Reintentar, sin cámaras (no se enseña el bloque, salvo a un superadministrador con números libres) y contenido. Se actualiza cada 30 segundos con la pestaña visible.

## Configuración

`docker-compose.yml` pasa al backend `FTP_IP_PUBLICA`, que ya está en el `.env` para el servidor FTP, para enseñarla en la ayuda. Si está vacía, la ayuda dice que falta en lugar de dar un dato inventado. No hay ninguna variable nueva que rellenar.

Sin `CAMARAS_CARPETA`, `libres` va vacía y no se puede asignar.

## Constitución

| Regla | Cómo se cumple |
|---|---|
| `ARQ-2`, `ARQ-3` | Las consultas de las rutas de configuración pasan al servicio nuevo |
| `ARQ-4` | Origen, dirección y nombre se guardan en una sola transacción |
| `API-3`, `API-4`, `API-7` | `origen` es un `Literal`, y las respuestas tienen esquema. La dirección no aparece en los errores |
| `API-9` | Sin paginar: son dos como mucho. El código ya lo explica |
| `DAT-1`, `DAT-4`, `DAT-8` | Migración nueva, y las reglas también en la base de datos |
| `SEG-1`, `SEG-14` | La dirección sigue cifrada y no se devuelve. La contraseña del FTP no pasa por PiarApp, y los comandos no contienen ninguna |
| `CAL-3` | Cada ruta prueba 401, 403, 404 de otro club y datos no válidos |
| `WEB-7`, `WEB-12`, `WEB-15`, `UX-7`, `UX-8` | Confirmaciones, sondeo solo visible, reglas en `lib/`, y avisos con icono y texto |
| `TRA-6` | Se eliminan los dos campos antiguos, la ruta retirada y `Recogida.tsx` |

No se pide ninguna excepción.

## Qué se ha probado

- **La migración, sobre el esquema real en SQLite,** de ida y vuelta, con las cuatro combinaciones de los campos antiguos. Cada una da el origen esperado. La tabla rechaza un origen desconocido y `http` sin dirección, y conserva el límite de dos cámaras.
- **Las copias antiguas:** leído en el código que un campo que falta toma su valor inicial. De ahí la traducción.

- **La migración en PostgreSQL,** en la CI del paso 1.

## Orden de construcción

Cada paso es una rama y un PR, con sus pruebas:

| Paso | Qué se entrega | Cubre | Estado |
|---|---|---|---|
| 1 | **Un solo origen**: campo, migración, copias, archivado, recogida y órdenes del VPS. La API actual sigue valiendo: activar la recogida pasa a HTTP, y pararla, a FTP. Se corrige el texto del interruptor | `ORI-1`, `ORI-3`, `ORI-4`, `ORI-8`, `ORI-15`, `ORI-16` | Hecho, integrado en `main` ([PR 24](https://github.com/whitegollum/PiarApp/pull/24)) |
| 2 | **Pantalla y API nuevas**: selector, desactivar, asignar, renombrar y ayuda del FTP. Se retira la ruta antigua. `FUNCTIONAL_SPECS.md` y `DEPLOYMENT.md` al día | `ORI-2`, `ORI-5` a `ORI-7`, `ORI-9` a `ORI-14`, `ORI-17`, `ORI-18` | Hecho, integrado en `main` ([PR 25](https://github.com/whitegollum/PiarApp/pull/25)) |

**Pruebas:**

- **Paso 1:** cada origen con fotos en las dos carpetas; un número sin club conserva las suyas; cambio con una foto en camino; migración de ida y vuelta; copia antigua con una cámara desactivada; una cámara que falla no afecta a la otra.
- **Paso 2:** permisos de cada ruta, asignación simultánea, `http` sin dirección no cambia nada, socio sin datos de configuración, y comandos correctos para cada cámara. Un administrador que no es superadministrador no ve los comandos. En el navegador, los tres orígenes, sus confirmaciones y un fallo al guardar, en móvil y escritorio.

**Antes de desplegar el paso 1:** si una cámara que envía por FTP tiene también la recogida activa, **quedará en HTTP y dejará de guardar las del FTP**. Hay que parar la recogida antes, o cambiarla después.

**Al desplegar el paso 2,** backend y versión 2 van juntos. Una pantalla antigua que siga abierta dará error al guardar, sin cambiar nada, hasta recargarla.

**Para volver atrás:** antes de poner la versión anterior del backend, `alembic downgrade 7e4b2c9a6d13`. No se recuperan las fotos descartadas entretanto.

## Lo que hace falta de otras personas

- Confirmar en el VPS si la cámara 1 tiene la recogida activa, antes de desplegar el paso 1.
