# Constitución del proyecto

> **Versión:** 1.1.1 · **Fecha:** 2026-12-29 · **Origen:** arquitectura de PiarApp (commit `b8180d3` y correcciones de seguridad posteriores)

Este documento fija las reglas de arquitectura de un proyecto nuevo a partir de lo aprendido en PiarApp. Se copia a la raíz del repositorio nuevo y manda sobre cualquier otra guía, plan o costumbre. Está escrito para personas y para agentes de código, y no hace falta tener PiarApp delante para aplicarlo.

**Cómo leerlo**

- **DEBE / NO DEBE**: obligatorio. Saltárselo exige una excepción registrada (sección 14).
- **DEBERÍA**: es la opción por defecto. Se puede cambiar explicando el motivo en el PR.
- **⚠ Corrige a PiarApp**: PiarApp no lo cumple, o solo en parte. No copies su código en ese punto. El anexo B resume estos casos.
- Cada regla tiene un identificador (`SEG-3`) para citarla en planes, revisiones y commits.

---

## 0. Ficha del proyecto nuevo

Rellénala antes de generar código. Si falta un dato, se pregunta; no se inventa.

| Dato | En PiarApp | Proyecto nuevo |
|---|---|---|
| Nombre y propósito en una frase | Gestión de clubes de aeromodelismo | `<…>` |
| **Organización**: la unidad que aísla los datos | Club | `<…>` |
| Entidad que une usuario y organización | `MiembroClub` | `<…>` |
| Roles dentro de la organización | `administrador`, `socio` | `<…>` |
| Idioma del dominio y de la interfaz | Español | `<…>` |
| Zona horaria de los usuarios | `Europe/Madrid` | `<…>` |
| Dato que nunca puede verse desactualizado | Canales de vuelo ocupados | `<…>` |
| Módulos opcionales (sección 11) | Google, correo, tareas programadas, archivos, IA | `<…>` |
| Dominio público y proxy | Traefik | `<…>` |

En el resto del documento, «organización» y `org_id` equivalen al club y a `club_id` de PiarApp. Usa el nombre real de tu dominio en el código. Si el proyecto no tiene organizaciones, registra una excepción a la sección 4.

---

## 1. Principios

1. **Monolito modular.** Una API, una base de datos y un frontal. Nada de microservicios, colas ni cachés externas sin una necesidad medida.
2. **El servidor decide.** Permisos, reglas de negocio y validación viven en la API. El frontal los repite solo para ayudar al usuario.
3. **Los datos de una organización no salen de ella.** Es el requisito de seguridad principal.
4. **Una forma de hacer cada cosa.** Un cliente HTTP, un sistema de migraciones, un módulo de permisos, un componente de formulario.
5. **El mismo código en todos los entornos.** Solo cambia la configuración.
6. **Fallar de forma visible.** Un error se propaga, se registra y se muestra. No se tapa.
7. **Lo mínimo que funciona.** Cada dependencia y cada abstracción se justifican por un uso actual.

---

## 2. Tecnología

| Capa          | Elección                                                |
| ------------- | ------------------------------------------------------- |
| API           | Python, FastAPI, Uvicorn                                |
| Datos         | SQLAlchemy 2, Alembic, Pydantic 2 y `pydantic-settings` |
| Base de datos | PostgreSQL en producción; SQLite admitido en desarrollo |
| Autenticación | JWT de acceso y de refresco, contraseñas con bcrypt     |
| Frontal       | React, TypeScript estricto, Vite, React Router          |
| Estilos       | CSS propio con variables; iconos `lucide-react`         |
| PWA           | `vite-plugin-pwa`                                       |
| Pruebas       | `pytest` y `httpx` en la API, Vitest en el frontal      |
| Despliegue    | Docker Compose, nginx, proxy TLS externo                |

- **TEC-1.** Las versiones de PiarApp no se copian a ciegas: el proyecto nuevo DEBE empezar con versiones estables con soporte y fijarlas (versiones exactas en Python, `package-lock.json` y `npm ci` en Node).
- **TEC-2.** NO DEBE haber dependencias sin uso. ⚠ Corrige a PiarApp: su frontal clásico instala Redux, Dexie, Axios y Tailwind sin usarlos.
- **TEC-3.** Las dependencias de pruebas DEBERÍAN ir separadas de las de producción. ⚠ Corrige a PiarApp.
- **TEC-4.** No se añade gestor de estado, librería de componentes ni framework CSS mientras basten contexto, *hooks* y CSS propio.
- **TEC-5.** Las versiones de Python y Node DEBEN fijarse en el repositorio y ser las mismas en local, CI y Docker. ⚠ Corrige a PiarApp.

---

## 3. Estructura y capas

```
/
├── CONSTITUTION.md
├── README.md                  # qué es, cómo arrancarlo, enlaces a docs/
├── docker-compose.yml         # producción
├── docker-compose.local.yml   # pila local aislada, con datos desechables
├── .env.example               # todas las variables, sin valores reales
├── docs/
├── backend/
│   ├── alembic/versions/
│   ├── app/
│   │   ├── main.py            # ensamblado: routers, middleware, errores, ciclo de vida
│   │   ├── config.py          # única lectura del entorno
│   │   ├── dependencies.py    # usuario actual y permisos
│   │   ├── database/          # engine, sesión, Base, ejecución de migraciones
│   │   ├── models/            # tablas SQLAlchemy
│   │   ├── schemas/           # contratos Pydantic
│   │   ├── routes/            # HTTP
│   │   ├── services/          # reglas de negocio e integraciones
│   │   └── utils/             # funciones puras y criptografía
│   ├── tests/
│   └── Dockerfile
└── frontend/
    ├── src/
    │   ├── App.tsx            # proveedores y mapa de rutas
    │   ├── lib/               # api, auth, hooks, tipos y lógica pura (sin JSX de pantalla)
    │   ├── components/        # piezas compartidas
    │   ├── pages/             # una por área funcional
    │   └── styles.css
    ├── nginx.conf.template
    └── Dockerfile
```

La API sigue un único sentido de dependencias:

```
routes ──► services ──► models ──► database
   └────► schemas ◄────┘
```

| Capa | Hace | No hace |
|---|---|---|
| `routes` | Recibe la petición, exige permisos, llama al servicio, devuelve el esquema | Consultas, reglas de negocio, `commit` |
| `services` | Reglas, consultas, transacciones | Conocer `Request`, `HTTPException` o códigos HTTP |
| `models` | Tablas, relaciones, restricciones | Lógica de aplicación |
| `schemas` | Validar la entrada y dar forma a la salida | Acceder a la base de datos |

- **ARQ-1.** Cada funcionalidad es un corte vertical con el mismo nombre en cada capa: `models/tarea.py`, `schemas/tarea.py`, `services/tarea_service.py`, `routes/tareas.py`, `tests/test_tareas.py`.
- **ARQ-2.** Las rutas NO DEBEN consultar la base de datos. ⚠ Corrige a PiarApp: el módulo de tareas comunitarias separa ruta y servicio, y ese es el modelo; noticias, eventos, clubes y administración consultan desde la ruta.
- **ARQ-3.** Los servicios reciben la sesión (`db: Session`) como argumento, y comunican los fallos con excepciones de dominio (`NoEncontrado`, `ReglaIncumplida`, `Conflicto`) que `main.py` traduce a HTTP en un solo sitio. ⚠ Corrige a PiarApp, que devuelve `{"error": "texto"}` y decide el código HTTP comparando el texto.
- **ARQ-4.** Un caso de uso es una transacción: un `commit` al final, no uno por paso.
- **ARQ-5.** Un subsistema grande y autónomo PUEDE ser un paquete propio (`app/agent/`) con sus modelos, esquemas, servicio y rutas.
- **ARQ-6.** Un archivo DEBERÍA dividirse al pasar de unas 400 líneas o al mezclar dos áreas. ⚠ Corrige a PiarApp, con archivos de rutas de unas 1.000 líneas.
- **ARQ-7.** Con SQLAlchemy síncrono, los endpoints que usan la base de datos DEBERÍAN declararse con `def`, para que FastAPI los ejecute en su *pool* de hilos y no bloqueen el bucle de eventos. `async def` se reserva para E/S asíncrona real. ⚠ Corrige a PiarApp.

---

## 4. Organizaciones, roles y permisos

- **ORG-1.** `Usuario` es global. La pertenencia es una entidad propia, con `usuario_id`, `org_id`, `rol` y `estado`, y restricción única sobre la pareja usuario y organización.
- **ORG-2.** Toda tabla con datos de una organización DEBE tener `org_id` obligatorio, con clave foránea e índice, o colgar de una que lo tenga.
- **ORG-3.** La organización va en la ruta: `/api/<organizaciones>/{org_id}/<recurso>/{id}`.
- **ORG-4.** Toda lectura, edición y borrado DEBE filtrar por `id` **y** `org_id` en la misma consulta. Quien no pertenece a la organización de la URL recibe 403; si pertenece, pero el elemento es de otra, 404. Comprobar el rol en la organización de la URL y luego buscar solo por `id` deja tocar datos ajenos; a PiarApp le pasó con las tareas.
- **ORG-5.** Los permisos DEBEN estar en un solo módulo, como dependencias de FastAPI: `usuario_actual`, `requiere_miembro`, `requiere_admin`, `requiere_superadmin`. ⚠ Corrige a PiarApp, que repite estas comprobaciones en cada archivo con criterios distintos.
- **ORG-6.** Solo cuenta la pertenencia con `estado = activo`, también para administradores. ⚠ Corrige a PiarApp: varios permisos de administrador no miran el estado.
- **ORG-7.** Roles y estados son un `Enum` único, compartido por modelos, esquemas y permisos. Un rol que no se usa no se declara ni se comprueba. ⚠ Corrige a PiarApp, cuya API deja asignar diez roles, como `propietario` o `editor`, que solo parte de los permisos reconoce.
- **ORG-8.** El superadministrador es un indicador global del usuario, no un rol de organización. Su alcance se define en `requiere_*`, no en cada endpoint.
- **ORG-9.** Denegar por defecto: todo endpoint exige sesión salvo que esté en una lista explícita de públicos.
- **ORG-10.** «Solo el autor o un administrador» se comprueba en la API después de verificar la pertenencia. Ocultar el botón no es un permiso.

---

## 5. Contrato de la API

- **API-1.** Todo cuelga de `/api`. Recursos en plural, `kebab-case` y un único idioma. ⚠ Corrige a PiarApp, que mezcla `/clubes` y `/clubs`.
- **API-2.** Cada recurso tiene tres esquemas: `XCreate`, `XUpdate` (todo opcional, aplicado con `exclude_unset=True`) y `XResponse` (`from_attributes=True`).
- **API-3.** `XUpdate` DEBE tener los mismos límites que `XCreate`. Los valores cerrados se declaran con `Enum` o `Literal`.
- **API-4.** Todo endpoint DEBE declarar un `response_model` concreto, nunca `dict` ni `list` sin tipo. Así ningún campo interno sale por accidente y OpenAPI sirve de contrato. ⚠ Corrige a PiarApp, que no lo declara en todos.
- **API-5.** Códigos: 200 lectura y edición, 201 creación, 204 borrado, 400 regla incumplida, 401 sin sesión válida, 403 sin permiso, 404 no existe o el elemento es de otra organización, 409 conflicto, 422 validación, 500 fallo interno. `HTTPBearer` de FastAPI puede responder 403 cuando falta la sesión: se usa con `auto_error=False` y se devuelve 401. Usar una integración sin configurar es un 400 con un mensaje claro, no un 500. ⚠ Corrige a PiarApp, que responde 200 en casi todas las creaciones y borrados.
- **API-6.** Los errores son siempre `{"detail": …}`: un texto que se puede enseñar al usuario, o la lista de validación de FastAPI en los 422.
- **API-7.** El manejador de errores 422 NO DEBE volver a leer el cuerpo de la petición (se queda esperando para siempre) ni registrar los valores recibidos (pueden ser contraseñas).
- **API-8.** Los errores 500 devuelven un texto genérico; el detalle va solo al registro. ⚠ Corrige a PiarApp, cuyas rutas de administración devuelven el texto de la excepción.
- **API-9.** Todo listado DEBE estar paginado, con límite por defecto y máximo. ⚠ Corrige a PiarApp, donde la mayoría de listados no lo están y ninguno fija un máximo.
- **API-10.** Las acciones que no son edición de campos son un `POST` con verbo: `/tareas/{id}/aprobar`.
- **API-11.** Los archivos se devuelven con ruta relativa (`/uploads/…`), nunca con el host interno. ⚠ Corrige a PiarApp.
- **API-12.** `GET /api/health` DEBE comprobar también la base de datos. ⚠ Corrige a PiarApp, que solo confirma que el proceso responde.

---

## 6. Datos y migraciones

- **DAT-1.** Alembic es la **única** vía para cambiar el esquema. NO DEBE haber SQL suelto, scripts de parcheo ni `ALTER TABLE` dentro de rutas o servicios. ⚠ Corrige a PiarApp, que conserva las tres cosas.
- **DAT-2.** La migración inicial DEBE describir las tablas tal como eran en ese momento, con `op.create_table`. NO DEBE depender de los modelos (`Base.metadata`): crearía el esquema de *hoy*, y las migraciones siguientes intentarían añadir columnas que ya existen; a PiarApp le pasó. Para adoptar una base que ya tiene tablas, PUEDE usar `create_all` sobre una copia fija escrita en la propia migración, que se salta las existentes.
- **DAT-3.** Las migraciones se aplican antes de servir tráfico, y si fallan la aplicación NO DEBE arrancar. Con más de una réplica se ejecutan como paso previo del despliegue.
- **DAT-4.** Una migración publicada no se edita; se añade otra. Única salvedad: la que falla en una base vacía, y solo si el cambio no altera las bases ya migradas y una prueba lo demuestra. Cada una se revisa a mano, aunque se haya autogenerado.
- **DAT-5.** Las pruebas DEBEN ejecutar `alembic upgrade head` desde una base vacía, en PostgreSQL.
- **DAT-6.** Si se admite SQLite, `env.py` usa `render_as_batch`, y el código no emplea nada exclusivo de un motor sin alternativa.
- **DAT-7.** Los modelos se importan en un único sitio (`models/__init__.py`), que usan la aplicación, Alembic y las copias. ⚠ Corrige a PiarApp, que repite la lista en tres archivos.
- **DAT-8.** Las reglas de integridad se declaran también en la base de datos: claves foráneas, únicos y `NOT NULL`. Aforos y plazas se comprueban en la misma transacción que la inscripción, con bloqueo o restricción. ⚠ Corrige a PiarApp, que cuenta los inscritos en un evento sin bloqueo: dos a la vez pueden superar el aforo.
- **DAT-9.** Los instantes se guardan en UTC con zona (`DateTime(timezone=True)`, `datetime.now(timezone.utc)`). Las horas «de pared», como la de un evento, se guardan con su zona o se documentan como locales. `utcnow()` y `now()` sin zona están prohibidos. ⚠ Corrige a PiarApp, que mezcla las tres formas.
- **DAT-10.** Toda tabla lleva fecha de creación y de actualización, con los mismos nombres en todo el proyecto. ⚠ Corrige a PiarApp, que mezcla `created_at` y `fecha_creacion`.
- **DAT-11.** Los correos se normalizan (`strip().lower()`) en un único punto antes de guardar o buscar, con unicidad sin distinguir mayúsculas.
- **DAT-12.** Conexión a PostgreSQL con `pool_pre_ping` y `pool_recycle`.
- **DAT-13.** Las copias son un export lógico independiente del motor, con versión de formato, y se hace una copia de seguridad antes de restaurar. Se complementan con las del propio PostgreSQL, y la restauración se ensaya.

---

## 7. Seguridad

- **SEG-1.** Ningún secreto entra en el repositorio, tampoco los que la aplicación genera al funcionar, como tokens OAuth o cachés de sesión. Tampoco contraseñas ni direcciones internas en scripts de diagnóstico. El directorio de datos de ejecución va entero en `.gitignore` y `.dockerignore`; las plantillas que sí se versionan viven en otra carpeta. ⚠ Corrige a PiarApp, que publicó tokens y una contraseña, y mezcla plantillas y datos en `backend/data/agent/`.
- **SEG-2.** Un escáner de secretos DEBE ejecutarse en CI y DEBERÍA hacerlo antes de cada commit. Un secreto publicado se revoca: borrarlo del historial no basta.
- **SEG-3.** La aplicación NO DEBE arrancar en producción con `SECRET_KEY` vacía o de ejemplo. ⚠ Corrige a PiarApp, que trae un valor por defecto.
- **SEG-4.** Token de acceso corto (15 minutos) y de refresco más largo (7 días), con un campo de tipo que se comprueba en ambos sentidos.
- **SEG-5.** Cada petición autenticada y cada refresco DEBEN comprobar que el usuario existe y sigue activo.
- **SEG-6.** Los tokens de refresco DEBERÍAN rotar y poder revocarse al cerrar sesión o cambiar la contraseña, y viajar en una cookie `HttpOnly`, `Secure` y `SameSite`. PiarApp usa `localStorage` y no revoca; mantenerlo exige una excepción registrada.
- **SEG-7.** Los tokens de un solo uso (invitación, restablecer contraseña) se generan con `secrets.token_urlsafe(32)`, caducan, se invalidan al usarse y DEBERÍAN guardarse como *hash*. ⚠ Corrige a PiarApp, que guarda sin *hash* el de restablecer la contraseña.
- **SEG-8.** Los flujos públicos no revelan si un correo existe: misma respuesta en todos los casos.
- **SEG-9.** Inicio de sesión, registro, restablecimiento y enlaces públicos DEBEN tener límite de intentos. ⚠ Corrige a PiarApp.
- **SEG-10.** No se marca un correo como verificado sin verificarlo. Vincular una cuenta externa por correo exige que el proveedor lo haya verificado. ⚠ Corrige a PiarApp.
- **SEG-11.** El primer superadministrador se crea en una pantalla que solo funciona mientras no hay usuarios. En producción DEBERÍA exigir además un código de arranque.
- **SEG-12.** Los documentos personales NO DEBEN servirse como estáticos públicos: se descargan por un endpoint que comprueba que quien pide es el titular o un administrador de una organización común. Los demás miembros solo reciben lo que la interfaz les enseña; los datos personales se vacían en la API, no en la pantalla. ⚠ Corrige a PiarApp, cuyo listado de miembros aún da el email a todo el club.
- **SEG-13.** Las subidas validan tamaño y contenido real (no solo el `Content-Type` declarado), y se guardan con nombre aleatorio y una extensión elegida por el servidor. Los formatos que pueden llevar código (HTML, SVG) se rechazan, y la carpeta se sirve con `nosniff` y `Content-Security-Policy: sandbox`. A PiarApp se le podía subir una página HTML como si fuera una imagen; con la sesión en `localStorage`, eso permite robarla.
- **SEG-14.** Las credenciales guardadas en la base de datos (SMTP, OAuth) DEBEN cifrarse y nunca devolverse por la API. ⚠ Corrige a PiarApp, que oculta la contraseña SMTP en las respuestas pero la guarda sin cifrar.
- **SEG-15.** CORS con lista explícita por entorno, sin IP de desarrollo en el código. ⚠ Corrige a PiarApp, que las lleva en `config.py`. nginx añade `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy`.
- **SEG-16.** Los contenedores DEBERÍAN ejecutarse con un usuario sin privilegios. ⚠ Corrige a PiarApp.

---

## 8. Configuración y registro

- **CFG-1.** Solo `config.py` lee el entorno, mediante una clase `Settings`. El resto importa `settings`.
- **CFG-2.** Toda variable aparece en `.env.example` una sola vez, con comentario y sin valor real. ⚠ Corrige a PiarApp, que repite dos.
- **CFG-3.** Lo que cambia un administrador sin redesplegar (SMTP, copias, textos) va en una tabla de configuración. El orden es fijo: base de datos, después entorno, después valor por defecto.
- **CFG-4.** Las integraciones son opcionales: sin credenciales, la aplicación arranca y esa función se muestra como no disponible.
- **CFG-5.** Lo que Vite incrusta (`VITE_*`) es público. Ahí no va ningún secreto.
- **CFG-6.** Se registra con `logging`, nunca con `print`. Se anotan identificadores, no correos, cuerpos, tokens ni contraseñas. ⚠ Corrige a PiarApp en algunos puntos.
- **CFG-7.** Un `except` solo captura lo que sabe tratar. Capturar `Exception` se limita a las fronteras (manejador global, trabajo programado, integración externa) y siempre registra la traza.

---

## 9. Frontal

La referencia es `frontend-v2/` de PiarApp, no `frontend/`.

- **WEB-1.** `lib/api.ts` es el **único** archivo que llama a la API: también para archivos y descargas. Un servicio externo, como el tiempo, va en su propio archivo de `lib/` y nunca recibe el token. Se encarga del token, el tiempo máximo, los errores y el JSON. ⚠ Corrige al frontal clásico, que lo repite en varios servicios.
- **WEB-2.** Ante un 401 se refresca una sola vez, y las peticiones simultáneas esperan al mismo refresco. Cada petición se reintenta como mucho una vez.
- **WEB-3.** Un fallo del servidor o de la red no cierra la sesión; un token rechazado, sí.
- **WEB-4.** Los errores se convierten en un `ApiError` con estado y un mensaje legible, incluidos los 422 con el nombre del campo.
- **WEB-5.** Las lecturas usan un único *hook* (`useApi`) que descarta respuestas antiguas y expone `datos`, `error`, `cargando` y `recargar`.
- **WEB-6.** Toda pantalla con datos resuelve cuatro estados: cargando, error con botón de reintentar, vacío y contenido.
- **WEB-7.** Toda acción bloquea su botón mientras se ejecuta y avisa del resultado. Lo irreversible pide confirmación diciendo qué se pierde.
- **WEB-8.** Los formularios se describen como una lista de campos que pinta un componente común.
- **WEB-9.** El estado compartido va en contextos pequeños por ámbito: sesión, avisos y organización actual. Lo demás es local.
- **WEB-10.** Las rutas se declaran en `App.tsx`, protegidas por rutas padre (`Privada`, `SoloAdmin`). Las pantallas pesadas o poco usadas se cargan con `lazy`.
- **WEB-11.** Las URL que salen en correos y QR son un contrato: no cambian sin redirección.
- **WEB-12.** Los datos en vivo se consultan por sondeo, solo con la pestaña visible y también al volver a ella. Si se pierde la conexión, se indica. WebSocket solo si el sondeo no basta.
- **WEB-13.** El *service worker* guarda la aplicación, **nunca** las respuestas de `/api`.
- **WEB-14.** TypeScript en modo `strict`, sin variables sin usar. Los tipos de la API DEBERÍAN generarse desde OpenAPI. `any` se justifica.
- **WEB-15.** Las reglas y las fechas se extraen a funciones puras en `lib/`, y ahí se prueban.
- **WEB-16.** Un rediseño grande convive con el anterior en su propia carpeta y contenedor, con la misma API y las mismas rutas. Al terminar, el antiguo se retira en una fecha acordada.

---

## 10. Experiencia de uso

- **UX-1.** Primero el móvil. Barra inferior con las secciones principales y «Más» para el resto.
- **UX-2.** Colores, radios y tipografía son variables CSS en `:root`. Ningún color suelto en los componentes, salvo dentro de ilustraciones.
- **UX-3.** Una acción principal por tarjeta o pantalla. Las de administración van aparte de las del usuario.
- **UX-4.** Los errores de formulario se muestran en el propio formulario y sin perder lo escrito.
- **UX-5.** Textos cortos, en el idioma del usuario y con verbos: «Guardar cambios», no «Enviar». Sin códigos ni términos técnicos.
- **UX-6.** Iconos de una sola librería. No se usan emojis como iconos.
- **UX-7.** Accesibilidad obligatoria: `label` asociado a cada campo, `aria-label` en botones de solo icono, foco visible, contraste AA, `<dialog>` para modales y zonas táctiles de al menos 44 px.
- **UX-8.** El color nunca es la única señal de un estado.

---

## 11. Módulos opcionales

Se incluyen solo si la ficha los marca.

**Tareas programadas**
- **OPC-1.** Un planificador central (APScheduler) que arranca y se detiene con la aplicación, con zona horaria explícita e identificador por trabajo.
- **OPC-2.** Cada trabajo abre y cierra su sesión, llama a un servicio, se puede repetir sin duplicar efectos, y el fallo de una organización no detiene a las demás.
- **OPC-3.** Con más de un proceso, el planificador se ejecuta en uno solo.

**Correo**
- **OPC-4.** Un único servicio de envío. Los datos del usuario se escapan en el HTML. Un fallo de envío no deshace la operación, pero se registra y el administrador puede verlo y reenviar. ⚠ Corrige a PiarApp, que no escapa los nombres.
- **OPC-5.** Los enlaces salen de la URL pública configurada, no de la petición.

**Acceso con Google**
- **OPC-6.** Flujo de código con el secreto solo en el servidor y parámetro `state` verificado. La misma cuenta se vincula por correo verificado.

**Asistente de IA**
- **OPC-7.** Los proveedores implementan una interfaz común (`list_models`, `chat`) con respuesta normalizada, y se eligen con una factoría.
- **OPC-8.** Las herramientas actúan llamando a la API con el token del usuario. El asistente NO DEBE tener más permisos que quien le habla, ni acceso directo a la base de datos.
- **OPC-9.** Borrar, invitar o cambiar permisos exige una confirmación que impone el código, no solo las instrucciones del modelo. ⚠ Corrige a PiarApp.
- **OPC-10.** Límites explícitos de iteraciones, historial y tokens. Los mensajes se guardan por usuario y organización.
- **OPC-11.** Las instrucciones del asistente son Markdown versionado. Lo que devuelven las herramientas se trata como dato, no como orden.

**Acceso de invitados**
- **OPC-12.** Sesión propia con token opaco, limitada a una organización y a unas acciones concretas, y con limpieza automática.

---

## 12. Pruebas y calidad

- **CAL-1.** Las pruebas de la API recorren HTTP con `httpx.ASGITransport` y una base de datos propia.
- **CAL-2.** `conftest.py` DEBE fijar el entorno de pruebas antes de importar la aplicación, crear una base aislada, aplicar las migraciones y ofrecer *fixtures* de cliente, usuario y organización. Las pruebas NO DEBEN tocar la base de desarrollo ni depender del orden. ⚠ Corrige a PiarApp, que aísla bien la base, pero repite ayudantes en varios archivos y crea las tablas desde los modelos.
- **CAL-3.** Cada recurso nuevo prueba, como mínimo: caso correcto, sin sesión (401), sin permiso (403), datos no válidos (422) y **aislamiento**: un usuario ajeno a la organización (403) y un elemento de otra organización pedido desde la propia (404).
- **CAL-4.** Un arreglo incluye una prueba que falla sin él.
- **CAL-5.** `pytest.skip` no se usa para tapar una preparación que falla. Las marcas desconocidas DEBEN dar error (`--strict-markers`): con una marca de un complemento no instalado, `pytest` omite las pruebas sin fallar.
- **CAL-6.** El frontal prueba sus funciones puras y, como mínimo, el flujo de acceso y el principal del producto.
- **CAL-7.** CI DEBE ejecutar en cada PR: formato y *lint*, tipos, pruebas de la API, migraciones desde cero, pruebas y compilación del frontal, y escáner de secretos. Sin CI en verde no se integra. ⚠ Corrige a PiarApp, que no tiene CI en el repositorio.
- **CAL-8.** Una prueba comprueba también que su preparación funcionó, y no acepta una lista vacía como éxito: `all(...)` sobre una lista vacía siempre es cierto.

---

## 13. Despliegue y forma de trabajo

**Despliegue**
- **DES-1.** Producción es `docker compose up -d --build` con tres servicios: base de datos, API y frontal.
- **DES-2.** Solo el frontal llega al proxy. nginx sirve la aplicación y reenvía `/api` y `/uploads`, de modo que todo comparte origen. La base de datos y la API no publican puertos.
- **DES-3.** Los servicios tienen `healthcheck`, y la API espera a que la base de datos esté sana. ⚠ Corrige a PiarApp, cuya API no tiene `healthcheck`.
- **DES-4.** El frontal se compila en varias etapas y la imagen falla si fallan sus pruebas.
- **DES-5.** Los archivos con *hash* se guardan un año en caché; `index.html`, nunca.
- **DES-6.** Datos, subidas y base de datos van en volúmenes con nombre. Dominios y redes se configuran con variables, no en el YAML. ⚠ Corrige a PiarApp, que lleva el dominio escrito en el Compose de producción.
- **DES-7.** La pila local usa otro nombre de proyecto y otros volúmenes, y el script de datos de ejemplo se niega a ejecutarse fuera de `localhost`. Los datos de ejemplo no se generan desde la API de producción. ⚠ Corrige a PiarApp, que sí los genera desde ella.

**Forma de trabajo**
- **TRA-1.** Una rama por cambio (`feat/…`, `fix/…`) y PR hacia `main`, que siempre se puede desplegar.
- **TRA-2.** Commits convencionales (`feat:`, `fix:`, `style:`…) que explican el porqué.
- **TRA-3.** El dominio se nombra en el idioma de la ficha, y lo técnico en inglés cuando es lo habitual. Los identificadores usan solo ASCII. ⚠ Corrige a PiarApp (`contraseña_hash`).
- **TRA-4.** Los comentarios explican motivos y trampas, no lo que ya dice el código.
- **TRA-5.** `docs/` contiene: visión y estado, requisitos funcionales, arquitectura, normas de interfaz y despliegue. Se actualizan en el mismo PR que el cambio, y lo que deja de ser cierto se borra.
- **TRA-6.** El código que deja de usarse se elimina junto con sus pruebas, scripts, dependencias, variables y documentación.
- **TRA-7.** En la raíz del backend no hay scripts sueltos: van en `scripts/`, documentados, o en `tests/`. ⚠ Corrige a PiarApp.

---

## 14. Gobierno

- **Prioridad:** esta constitución, después las especificaciones, después los planes, después las preferencias de quien programa o del agente.
- **Excepciones:** se anotan en la tabla con regla, motivo, responsable y fecha de revisión. Una excepción sin fecha no vale.
- **Cambios:** por PR propio, actualizando la versión. Mayor si se quita o invierte una regla, menor si se añade, parche si solo se aclara.
- **Revisión:** cada PR indica qué reglas toca. Quien revisa rechaza los incumplimientos sin excepción registrada.

| Regla | Motivo | Responsable | Revisar el |
|---|---|---|---|
| — | — | — | — |

---

## Anexo A. Generar el proyecto nuevo

**Orden de construcción.** No se pasa al punto siguiente sin que el anterior funcione y tenga pruebas.

1. Rellenar la ficha y anotar las excepciones.
2. Esqueleto: estructura, configuración, `health`, Compose local y CI en verde.
3. Base de datos: sesión, migración inicial explícita y prueba desde cero.
4. Usuarios y sesión: registro, acceso, refresco, primer administrador.
5. Organización, pertenencia y dependencias de permisos, con pruebas de aislamiento.
6. Base del frontal: cliente de API, sesión, componentes comunes y navegación.
7. **Un** recurso completo de extremo a extremo, que servirá de modelo a los demás.
8. Resto de recursos, uno por PR.
9. Módulos opcionales.
10. Despliegue, copias y ensayo de restauración.

**Lista para cada recurso**

- [ ] Modelo con `org_id`, índices y restricciones, y migración revisada
- [ ] `XCreate`, `XUpdate` y `XResponse` con los mismos límites
- [ ] Servicio con las reglas, que filtra siempre por organización
- [ ] Ruta fina con dependencia de permisos y `response_model`
- [ ] Pruebas de `CAL-3`
- [ ] Pantallas con los cuatro estados de `WEB-6`
- [ ] Documentación actualizada

**Texto para el agente que lo genere**

> Lee `CONSTITUTION.md` entero antes de escribir código. Si falta algún dato de la ficha, pregúntalo. Sigue el orden del anexo A y detente al acabar cada punto para enseñar el resultado de las pruebas. Cita las reglas que aplicas. Si una regla no encaja, propón una excepción; no te la saltes. Si consultas PiarApp como ejemplo, no copies nada de lo que aparece en el anexo B.

---

## Anexo B. Qué copiar de PiarApp y qué no

**Buenos ejemplos**

| Patrón | Dónde |
|---|---|
| Ruta fina y servicio | `backend/app/routes/tareas_comunitarias.py` y su servicio (salvo `ARQ-3` y tres consultas que quedan en la ruta) |
| Esquemas con límites iguales al crear y al editar | `backend/app/schemas/tareas_comunitarias.py` |
| Manejador de errores 422 | `backend/app/main.py` |
| Alembic para dos motores y migración inicial explícita | `backend/alembic/env.py`, `backend/alembic/versions/0001_initial_schema.py` |
| Pruebas de aislamiento y de instalación desde cero | `backend/tests/test_permisos_y_migraciones.py` |
| Base de pruebas aislada (salvo que no aplica las migraciones) | `backend/tests/conftest.py`, `backend/pytest.ini` |
| Datos personales según quién pregunta | `backend/app/routes/socios.py`, `backend/tests/test_socios.py`   |
| Validación de imágenes subidas | `backend/app/routes/uploads.py`, `backend/tests/test_subidas.py` |
| Export lógico | `backend/app/services/data_transfer.py` |
| Restablecer contraseña sin revelar cuentas | `backend/app/routes/auth.py` |
| Proveedores de IA y herramientas con el token del usuario | `backend/app/agent/providers/`, `backend/app/agent/tools.py` |
| Cliente de API, sesión y *hooks* | `frontend-v2/src/lib/` |
| Componentes y formulario comunes | `frontend-v2/src/components/ui.tsx`, `Formulario.tsx` |
| Imagen, nginx y pila local | `frontend-v2/Dockerfile`, `frontend-v2/nginx.conf.template`, `frontend-v2/docker-compose.local.yml` |

**No copiar**

| Problema                                                         | Dónde                                                                     | Regla  |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------- | ------ |
| Plantillas y tokens en la misma carpeta                          | `backend/data/agent/`                                                     | SEG-1  |
| Email de cada miembro visible para todo el club                  | `backend/app/routes/clubes.py` (`listar_miembros`)                        | SEG-12 |
| `ALTER TABLE` dentro de rutas y servicios                        | `backend/app/routes/admin.py`, `backend/app/services/email_service.py`    | DAT-1  |
| Permisos repetidos y con criterios distintos                     | `backend/app/routes/*.py`                                                 | ORG-5  |
| Contraseña SMTP en texto plano                                   | `backend/app/models/system_config.py`                                     | SEG-14 |
| Consultas y reglas en las rutas                                  | `noticias.py`, `eventos.py`, `clubes.py`, `admin.py`                      | ARQ-2  |
| Generador de datos de ejemplo en la API                          | `backend/app/routes/clubes.py`                                            | DES-7  |
| `fetch` fuera del cliente común                                  | `frontend/src/services/socioService.ts`                                   | WEB-1  |
| Correos que no escapan los nombres                               | `backend/app/services/email_service.py`                                   | OPC-4  |
| Administradores sin comprobar si siguen activos                  | `backend/app/routes/clubes.py`, `eventos.py`, `noticias.py`, `productos.py` | ORG-6  |
| Errores internos en la respuesta                                 | `backend/app/routes/admin.py`                                             | API-8  |
| Aforo sin bloqueo                                                | `backend/app/routes/eventos.py`                                           | DAT-8  |
| Token de restablecer sin *hash*                                  | `backend/app/routes/auth.py`                                              | SEG-7  |
