# Plan para que PiarApp cumpla la constitución

> **Fecha:** 2026-12-29, revisado el 2026-12-30 sobre `main` (`2caae2a`) · **Estado:** aprobado el 2026-12-29. Fases 0, 1 y 2 hechas, salvo los restos de 2.3 · **Base:** los avisos «⚠ Corrige a PiarApp» de [CONSTITUTION.md](../CONSTITUTION.md), medidos en el código.

## Cómo se trabaja

- Cada bloque (`1.1`, `1.2`…) es una rama y un PR. Se puede parar entre bloques sin dejar nada a medias.
- Cada arreglo lleva una prueba que falla sin él (`CAL-4`). Al cerrar un bloque se quita su aviso de la constitución.
- **Tamaño:** S, unos pocos archivos; M, un área; L, varias áreas o cambio de contrato.
- **Migración** señala los cambios que tocan la base de datos: exigen una copia antes de desplegar y no se deshacen solo con volver a la versión anterior.

## Resumen

| Fase | Qué consigue | Tamaño | Migración | Estado |
|---|---|---|---|---|
| 0. Asegurar lo hecho | Los arreglos ya terminados llegan a producción | S | No | Hecha |
| 1. Cerrar accesos | Nadie desactivado conserva permisos; correos y errores seguros | M | No | Hecha, con restos en 2.3 |
| 2. Red de seguridad | Cada cambio se prueba solo, también en PostgreSQL | M | No | Hecha, salvo 2.3 |
| 3. Cuentas y secretos | Contraseñas, tokens y arranque protegidos | L | Sí | Pendiente |
| 4. Datos y contrato | Aforos fiables, listados con límite, esquema en un solo sitio | L | Sí | Pendiente |
| 5. Orden interno | Reglas en servicios y rutas pequeñas | L | No | Pendiente |
| 6. Frontal clásico | Un único cliente de API y sin dependencias sobrantes | M | No | Pendiente |

---

## Fase 0. Asegurar lo hecho

- **0.1** Hecho ([PR 4](https://github.com/whitegollum/PiarApp/pull/4)): aislamiento entre clubes, documentos, socios, subidas, migración inicial y pruebas.
- **0.2** Hecho. El 2026-12-30, producción respondía con rutas del [PR 15](https://github.com/whitegollum/PiarApp/pull/15), posterior a los arreglos. La copia previa y la revisión de `uploads/images` las da por cerradas el responsable del proyecto; no constan aquí.
- **0.3** Hecho: la sesión de OpenAI publicada está revocada y el servidor OpenClaw ya no existe.

## Fase 1. Cerrar accesos

- **1.1 Permisos en un solo módulo** · `ORG-5`, `ORG-6`, `ORG-7` · Hecho ([PR 5](https://github.com/whitegollum/PiarApp/pull/5)), con dos restos en 2.3. Una migración convierte los roles antiguos, y una prueba recorre todas las rutas de club con un usuario ajeno, uno desactivado y un administrador desactivado.
- **1.2 Correos** · `OPC-4`, parte de `CFG-6` · Hecho ([PR 6](https://github.com/whitegollum/PiarApp/pull/6) y [PR 7](https://github.com/whitegollum/PiarApp/pull/7)), con un resto en 2.3.
- **1.3 Errores y orígenes** · `API-8`, `SEG-15` · Hecho ([PR 8](https://github.com/whitegollum/PiarApp/pull/8)).

## Fase 2. Red de seguridad

- **2.1 Integración continua** · `TEC-3`, `TEC-5`, `SEG-2`, parte de `CAL-7` · Hecho ([PR 10](https://github.com/whitegollum/PiarApp/pull/10)).
- **2.2 Pruebas sobre la base real** · `DAT-5`, parte de `CAL-2` · Hecho ([PR 10](https://github.com/whitegollum/PiarApp/pull/10)). Toda la batería pasa en PostgreSQL y en SQLite, con las tablas creadas por las migraciones.

**2.3 Lo que quedó de las fases 1 y 2** · `CFG-6`, `ORG-5`, `ORG-7`, `CAL-2`, `CAL-7` · S
- Hecho: al crear una noticia, el registro ya no guarda el correo de quien la escribe ni el texto.
- El asistente registra el principio de cada respuesta, los datos con los que llama a sus herramientas (`agent/providers/openai_oauth.py`) y el texto de los errores que recibe (`agent/tools.py` y el mismo proveedor). Pueden incluir correos o códigos de acceso. Dejar solo identificadores, nombres de herramienta y códigos de estado.
- `routes/documentacion.py` comprueba por su cuenta si quien pide administra un club del titular. Llevarlo a `dependencies.py`.
- El estado de la pertenencia es texto libre. Declararlo una sola vez, como los roles.
- Llevar a `tests/ayudas.py` el registro y el acceso, que se repiten en varios archivos de pruebas.
- Añadir formato y *lint* a la integración continua, y decidir si se comprueban los tipos de Python.

---

## Fase 3. Cuentas y secretos

**3.1 Arranque seguro** · `SEG-3`, `CFG-2` · S · [Requisitos](especificaciones/arranque-seguro-requisitos.md), pendientes de aprobar
- En producción, no arrancar con `SECRET_KEY` vacía o de ejemplo. Limpiar las variables repetidas de `.env.example`.
- *Riesgo:* si producción usa hoy la clave de ejemplo, no arrancará. Cambiarla cierra todas las sesiones una vez.

**3.2 Restablecer contraseña** · `SEG-7` · S · Migración
- Guardar solo el *hash* del enlace. Los enlaces pendientes, que duran una hora, dejan de valer.

**3.3 Límite de intentos** · `SEG-9` · M
- En acceso, registro, restablecimiento y enlaces de invitado, por dirección y por cuenta.
- *Cuidado:* la dirección real llega a través de Traefik y nginx. Si se toma mal, se bloquea a todo el mundo a la vez.

**3.4 Correo verificado** · `SEG-10` · M · Migración
- Enviar un enlace de verificación al registrarse. Quien llega por invitación queda verificado, porque la recibió en su correo.
- Vincular Google solo si Google confirma el correo. Si la cuenta existente no estaba verificada, se anula su contraseña anterior: hoy alguien puede registrar el correo de otra persona y conservar el acceso cuando esta entre con Google.
- Las cuentas actuales se dan por buenas (decisión 2). Como ya no se distinguen, la anulación de la contraseña anterior solo protege a las cuentas nuevas.

**3.5 Contraseña SMTP cifrada** · `SEG-14` · M · Migración
- Cifrarla con una clave propia en el entorno. También sale en las copias de seguridad, que solo se podrán restaurar con esa clave.

**3.6 Asistente** · `OPC-9`, `SEG-1` · M
- Borrar, invitar, cambiar el código de acceso y modificar el club exigen un botón de confirmación en pantalla. Hoy solo se le pide al modelo en sus instrucciones.
- Separar las plantillas (versionadas, en el código) de los datos y tokens (volumen). Se respetan las personalizaciones guardadas en producción.

**3.7 Contenedor sin privilegios** · `SEG-16` · S
- *Riesgo:* los volúmenes actuales pertenecen a `root`; hay que cambiar su dueño una vez durante el despliegue.

## Fase 4. Datos y contrato de la API

**4.1 Aforos y duplicados** · `DAT-8` · M · Migración
- Bloquear el evento o la tarea mientras se cuenta y se inscribe. Las tareas tienen el mismo problema que los eventos.
- Añadir unicidad en pertenencia a club y en participación en tareas. *Antes:* buscar duplicados en producción.

**4.2 Un único camino para el esquema** · `DAT-1`, `DAT-7`, `TRA-7` · M
- Quitar los `ALTER TABLE` de `routes/admin.py`, `backend/migrations/` y los scripts de parcheo. Solo actúan con SQLite.
- Importar los modelos en un solo sitio. Mover o borrar los siete scripts sueltos de `backend/` (`run.py` se queda).
- *Antes:* confirmar que ninguna base antigua depende de ellos.

**4.3 Salud** · `API-12`, `DES-3` · S
- `/api/health` comprueba la base de datos. `healthcheck` de la API en Compose, y los frontales esperan a que esté sana.

**4.4 Listados con límite** · `API-9` · M
- Límite por defecto y máximo en todos. El frontal clásico pide 1.000 alertas y el nuevo 200: se ajustan a la vez.

**4.5 Respuestas con forma fija** · `API-4`, `API-1`, `API-11` · L
- Declarar un esquema concreto donde falta o es `dict` o `list`.
- Pasar `/clubs/…` a `/clubes/…`, manteniendo la dirección antigua durante una versión, porque los móviles pueden tener la aplicación en caché.
- Devolver los archivos subidos con ruta relativa.

**4.6 Despliegue** · `DES-6`, `DES-7` · S
- Dominio del Compose de producción por variable. *Antes de desplegar* hay que definirla en `.env`.
- Generar datos de ejemplo desde un script local y retirar la ruta de la API y su botón.

## Fase 5. Orden interno

Sin cambios visibles. Un PR por módulo, en este orden: productos, noticias, eventos, clubes, administración.

**5.1 Reglas en servicios** · `ARQ-2`, `ARQ-3`, `ARQ-6` · L
- Sacar las consultas de las rutas: `admin.py` tiene 44, `clubes.py` 19, `eventos.py` 14, `noticias.py` 9 y `productos.py` 6.
- Excepciones de dominio traducidas a HTTP en un solo sitio. Ya existe `ReglaIncumplida`, que usa el acceso a Robots; falta llevarla a tareas.
- Partir `admin.py` (971 líneas) y `clubes.py` (799) por áreas.

**5.2 Al tocar cada módulo** · `ARQ-7`, `API-5`, `DAT-9` · M
- Pasar a `def` los endpoints que solo usan la base de datos.
- Devolver 201 y 204 donde toca, comprobando antes que los dos frontales lo aceptan.
- Una única función para la hora actual en UTC, en lugar de las tres formas de hoy.

## Fase 6. Frontal clásico

`TEC-2`, `WEB-1` · M

Se mantiene (decisión 3), así que se arregla en lugar de retirarlo.

- **6.1** Quitar Redux, Dexie, Axios y Tailwind, que no se usan.
- **6.2** Llevar todas las llamadas a la API a `services/api.ts`: archivos, descargas, alertas, documentos, invitados y copias. Así todas renuevan la sesión caducada y muestran los errores igual.
- **6.3** Los cambios de contrato de la fase 4 se hacen y se prueban siempre en los dos frontales.

---

## Excepciones aceptadas

No se arreglan: el riesgo o el esfuerzo superan el beneficio. Sí obligan al proyecto nuevo.

| Regla | Qué se mantiene | Motivo | Revisar |
|---|---|---|---|
| `SEG-12` | Los miembros de un club ven los emails de los demás | Decidido el 2026-12-29 | Si cambia el criterio |
| `TRA-3` | La columna `contraseña_hash` | Renombrarla afecta a producción y a las copias, y no aporta nada al usuario | Con la próxima migración grande de usuarios |
| `DAT-10` | `created_at` y `fecha_creacion` conviven | Lo mismo; las tablas nuevas usan `fecha_creacion` | Igual |
| `DAT-9`, en parte | Las columnas de fecha existentes siguen sin zona | Son 65 de 72; convertirlas exige saber qué hora guarda cada una | Al cerrar la fase 5 |
| `SEG-6` | Sesión en `localStorage`, sin revocación | Cambia el acceso de los dos frontales; es más fácil cuando el clásico tenga un único cliente | Al cerrar la fase 6 |

## Decisiones tomadas (2026-12-29)

1. Los roles son dos: `administrador` y `socio`.
2. Las cuentas actuales sin verificar se dan por buenas; la verificación se exige solo a las nuevas.
3. El frontal clásico no se retira.
4. Se aceptan las excepciones de la tabla anterior.
