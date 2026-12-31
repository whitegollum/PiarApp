# Canales de vuelo: diseño técnico

> **Fecha:** 2026-12-30 · **Estado:** aprobado el 2026-12-30 · **Requisitos:** [canales-requisitos.md](canales-requisitos.md) (`CNL-1` a `CNL-29`)

## Resumen

- **Un dato nuevo por piloto:** `tecnologia`, analógica o digital, en las dos tablas que ya guardan quién está en cada canal. Se envía al entrar.
- **El servidor decide si se puede despegar**, con una sola función para socios e invitados, que mira el canal propio y los dos vecinos.
- **Los frontales pintan los avisos** con los datos del panel. No hace falta otra consulta: el panel ya se pide cada 5 segundos y ahora incluye la tecnología de cada uno.
- **Las gafas pasan de cinco opciones a siete** y se guardan en el dispositivo con una clave nueva.
- **La parte A no cambia de comportamiento.** Lo primero que se construye son sus pruebas, para demostrarlo.

## Piezas

| Pieza | Dónde | Qué hace |
|---|---|---|
| Columna `tecnologia` | `backend/app/models/canal.py`, `models/invitado.py` | Guarda la tecnología mientras se está en el canal |
| Migración | `backend/alembic/versions/` (nueva) | Añade la columna a las dos tablas |
| Esquemas | `backend/app/schemas/canal.py` | Tipo `Tecnologia`, campo en `CanalUsuario` y `OcuparCanalRequest`, y `TecnologiaRequest` (nuevo) |
| Regla y despegue | `backend/app/services/canal_service.py` | `interferencia` y `quien_impide_volar`, que sustituye a `hay_otro_volando` |
| Invitados | `backend/app/services/invitado_service.py` | Usa la misma función |
| Conflictos | `backend/app/utils/errores.py`, `app/main.py` | Excepción `Conflicto` (nueva), que `main.py` convierte en 409 |
| Rutas | `backend/app/routes/canales.py`, `routes/invitados.py` | Pasan la tecnología y añaden el cambio de tecnología |
| Gafas | `frontend-v2/src/lib/fpv.ts`, `frontend/src/utils/fpvSystems.ts` | Siete sistemas, cada uno con su tecnología |
| Avisos | `frontend-v2/src/lib/canales.ts`, `frontend/src/utils/interferencias.ts` (nuevo) | Funciones puras: qué canales interfieren y con quién |
| Pantallas de la versión 2 | `components/PanelCanales.tsx`, `components/Club.tsx`, `pages/Invitado.tsx`, `pages/Inicio.tsx` | Avisos, elección de gafas y despegue |
| Pantallas del clásico | `components/PanelCanales.tsx` (nuevo, común a `pages/ClubCanales.tsx` y `pages/ClubCanalesInvitado.tsx`), `components/TablaFrecuenciasModal.tsx`, y sus servicios | Lo mismo |
| Resumen del club, en el clásico | `pages/ClubDetail.tsx` | Su botón **A volar** sigue la misma regla y dice por qué no se puede despegar |

## Base de datos

| Tabla | Columna | Valores |
|---|---|---|
| `canal_ocupaciones` | `tecnologia`, texto de 10, admite nulo | `analogico`, `digital` |
| `invitado_sesiones` | Igual | Igual |

- **Nulo significa «no se sabe»** (`CNL-28`): quien entró antes del cambio o con una versión antigua de la aplicación. No se rellena por suposición.
- Una restricción `CHECK` impide otros valores.
- **Se borra sola** al salir del canal (`CNL-29`): la fila del socio desaparece, y en la del invitado se vacía junto con el canal.
- **Solo se guarda la tecnología, no las gafas.** Es lo único que necesita la regla.
- **Copias:** las dos tablas ya entran en la copia de seguridad, y la columna entra sola. Una copia antigua se restaura sin ella y queda en nulo.

## La regla

`interferencia(a, b)` compara a dos pilotos del mismo club. Es una función pura, sin base de datos:

| Canales | Tecnologías | Resultado |
|---|---|---|
| El mismo | Cualquiera | Lo de hoy: `segura`, salvo entre O4-5 y O4-6 |
| Vecinos | Una analógica y otra digital | `segura` |
| Vecinos | Las dos iguales | Ninguna |
| Vecinos | Alguna sin conocer | `posible` |
| Más lejos | Cualquiera | Ninguna |

«Vecino» es que los números de canal se diferencien en 1. Los números van por frecuencia, así que vale para todas las gafas. O4-5 y O4-6 son canal 5 (`CNL-24`).

**Al despegar** solo impide una interferencia `segura` con alguien que esté volando. Una `posible` avisa, pero no bloquea.

### Dos despegues a la vez

Hoy la API tiene un solo proceso y atiende estas rutas de una en una, lo que oculta el problema. Dejaría de hacerlo con más procesos, o al aplicar `ARQ-7`.

Despegar, entrar y cambiar de tecnología bloquean primero la fila del club, con `FOR NO KEY UPDATE`, y solo entonces leen quién vuela (`CNL-23`). Así:

- Dos operaciones de canales del mismo club esperan una a otra. Las de otros clubes no.
- Ese bloqueo no frena crear noticias o eventos del club, que solo consultan su clave.
- La reserva propia se lee **después** del bloqueo. El invitado ya viene leído de la ruta, así que se vuelve a leer.
- **El bloqueo se suelta antes de responder**, también cuando se rechaza la operación. Las rutas de hoy se atienden en un solo hilo: si una petición esperase el bloqueo de otra que aún no ha terminado, se pararía el servidor entero.
- Salir no necesita bloqueo. Aterrizar tampoco, pero comparte ruta con despegar y pasa por él: espera su turno y nunca se rechaza.

SQLite no tiene bloqueo de filas. Solo se usa en desarrollo, con un proceso.

## API

| Ruta | Quién puede | Cambio |
|---|---|---|
| `GET /api/clubes/{club_id}/canales` | Miembros activos | Cada usuario lleva `tecnologia` |
| `POST /api/clubes/{club_id}/canales/{n}/ocupar` | Miembros activos | Admite `tecnologia` en el cuerpo |
| `POST /api/clubes/{club_id}/canales/{n}/vuelo` | Miembros activos | Tiene en cuenta a los vecinos |
| `POST /api/clubes/{club_id}/canales/tecnologia` (nueva) | Miembros activos | Cambia la del piloto en su canal y devuelve el panel |
| `GET`, `ocupar` y `vuelo` de `/api/invitados/{token}/clubes/{club_id}/…` | Invitado con pase de ese club | Lo mismo |
| `POST /api/invitados/{token}/clubes/{club_id}/tecnologia` (nueva) | Invitado con pase de ese club | Lo mismo |

```json
{ "usuario_id": 7, "nombre": "Ana", "en_vuelo": true, "es_invitado": false, "sub_canal": null, "tecnologia": "digital" }
```

- `tecnologia` es opcional al entrar, para no romper las aplicaciones abiertas con la versión anterior. Si falta y se entra en O4-5 u O4-6, el servidor pone `digital`: esas frecuencias solo existen en DJI O4.
- Las rutas de socios que hoy no declaran `response_model` pasan a hacerlo (`API-4`).

| Situación | Respuesta |
|---|---|
| Despegar con alguien volando que interfiere | 409: «Ana está volando en el canal 4 (R4) e interfiere contigo» |
| Despegar sin estar en ese canal | 409: «No estás en este canal» |
| Cambiar de tecnología en vuelo | 409: «Aterriza antes de cambiar de gafas» |
| Cambiar de tecnología sin estar en un canal | 409: «No estás en ningún canal» |
| Entrar en O4-5 u O4-6 como analógico | 409 |
| `tecnologia` con otro valor | 422 |
| Sin sesión, o de otro club | 401 y 403 para socios; 404 con un pase que no es de ese club, como hoy |

El servidor no sabe qué gafas usa quien pregunta. Por eso da el número y el nombre de RaceBand. Justo después, la pantalla se actualiza y enseña el aviso con el nombre de sus gafas (`CNL-25`).

## Gafas

| Clave | Nombre | Tecnología | Canales |
|---|---|---|---|
| `analogico` | Analógico | Analógica | R1 a R8 |
| `o4race` | DJI O4 (Race) | Digital | R1 a R8 |
| `hdzero` | HDZero | Digital | R1 a R8 |
| `dji`, `o3`, `o4`, `walksnail` | Sin cambios | Digital | Sin cambios |

- **Clave nueva en el dispositivo:** `piar_gafas`, en lugar de `piar_fpv_system`. Si no existe, se aprovecha el valor antiguo, salvo `raceband`, que no dice la tecnología (`CNL-12`).
- **Por qué no se reutiliza la antigua:** si hubiera que volver a la versión anterior, el frontal clásico leería un valor que no conoce y la pantalla de canales fallaría.
- **Sin elegir**, también para quien entra por primera vez, los canales se ven con los nombres R1 a R8, pero no se puede entrar. Se pide elegir gafas en la misma pantalla. Hoy se daba por hecho RaceBand.
- **Quien ya estaba en un canal** puede despegar, aterrizar y salir aunque no haya elegido.
- **En la tabla de frecuencias**, las tres primeras comparten columna: son las mismas.

**Al cambiar de gafas estando en un canal**, la aplicación avisa al servidor solo si cambia la tecnología o no la tenía. En vuelo, las gafas de la otra tecnología quedan desactivadas (`CNL-14`). Si las nuevas no tienen ese canal, se avisa como hoy.

## Pantallas

Con las gafas elegidas, cada canal queda en uno de estos estados:

| Estado | Se ve |
|---|---|
| Libre | «Libre» |
| Con alguien dentro | Sus nombres, como hoy, y si son analógicos o digitales (`CNL-15`) |
| Con interferencias | Icono de aviso, «Ocupado» y «Interferencias con Ana (canal R4)». Si vuela, «en vuelo» |
| Con interferencias posibles | Icono de aviso y «Posibles interferencias con Ana (canal R4)». No dice «Ocupado» |
| Con las dos cosas | Primero quién está dentro y después las interferencias |

- **Uno mismo nunca se interfiere.** Hay que excluirlo a propósito: sin tecnología conocida, sus propios vecinos saldrían marcados.
- **Con varios pilotos**, se nombra a todos.
- **En tu canal**, el aviso distingue los casos: «Ana está volando aquí» y «Ana está volando en R4 y te interfiere». Los dos desactivan **A volar**, y si ya estás en el aire piden aterrizar.
- **Si quien interfiere está en tierra**, se avisa sin desactivar nada (`CNL-21`).
- **Manda la tecnología guardada en el servidor** si estás en un canal, por si usas dos dispositivos. Si no, la de las gafas elegidas.
- **Inicio de la versión 2:** los canales con interferencia segura no cuentan como libres. El aviso «No vueles» nombra también a quien vuela en un canal vecino.

El frontal clásico no enseña hoy ningún aviso al perder la conexión en el pase de invitado. No se cambia: `CNL-9` lo pide solo en la versión 2.

## Constitución

| Regla | Cómo se cumple, o qué excepción se pide |
|---|---|
| Principio 2 | El servidor decide el despegue. Los frontales repiten la regla solo para avisar antes |
| `ORG-4`, `ORG-5` | Todo filtra por `club_id`, con `requiere_miembro`. Los invitados, con su pase |
| `ARQ-3` | Lo nuevo lanza `Conflicto`, y `main.py` lo traduce. Se quita el `None` ambiguo que hoy devuelve el despegue |
| `API-3`, `API-4`, `API-10` | Valores cerrados con `Literal`, `response_model`, y acción con `POST` |
| `DAT-1`, `DAT-4` | Una migración de Alembic nueva |
| `DAT-8` | Restricción en la columna, y bloqueo al despegar |
| `WEB-1`, `WEB-7` | Se usan los clientes que ya existen en cada frontal, y los botones se bloquean como hoy |
| `WEB-15` | La regla va en funciones puras, con las mismas pruebas en los dos frontales |
| `UX-6`, `UX-8` | Icono de `lucide-react` y texto, no solo color |
| `CAL-3` | Permisos, validación y aislamiento de las dos rutas nuevas |
| `TRA-6` | `hay_otro_volando` y la opción `raceband` se eliminan |

No se pide ninguna excepción.

**La regla queda escrita tres veces**, en el servidor y en los dos frontales. Se acepta porque son pocas líneas y los frontales no comparten código. Las pruebas usan la misma tabla de casos en los tres.

## Qué se ha probado

No se ha programado ningún prototipo. Se ha contrastado con el código: cómo se guardan y se leen los canales, las copias de seguridad, el proceso único del servidor y qué haría el frontal clásico con un valor de gafas desconocido.

**Falta por probar:**

- El bloqueo en PostgreSQL. Es la única duda técnica, y la resuelve la prueba del paso 2.
- Que un canal de distancia baste en el campo. Lo dirá la prueba con pilotos.

## Orden de construcción

Cada paso es una rama y un PR, con sus pruebas:

| Paso | Qué se entrega | Cubre | Estado |
|---|---|---|---|
| 1 | **Pruebas de lo que ya hace el servidor**, sin cambiar código | `CNL-1` a `CNL-7`, `CNL-10` | Integrado ([PR 23](https://github.com/whitegollum/PiarApp/pull/23)) |
| 2 | **Servidor:** migración, tecnología, regla, bloqueo y rutas nuevas | `CNL-13`, `CNL-14`, `CNL-16`, `CNL-17`, `CNL-19`, `CNL-20`, `CNL-22` a `CNL-24`, `CNL-28`, `CNL-29` | Integrado ([PR 27](https://github.com/whitegollum/PiarApp/pull/27)) |
| 3 | **Versión 2:** gafas, avisos, Inicio y datos de prueba | `CNL-8`, `CNL-9`, `CNL-11`, `CNL-12`, `CNL-14`, `CNL-15`, `CNL-18`, `CNL-20`, `CNL-21`, `CNL-25` a `CNL-28` | Integrado ([PR 28](https://github.com/whitegollum/PiarApp/pull/28)) |
| 4 | **Frontal clásico**, y los canales en `FUNCTIONAL_SPECS.md` | Lo mismo que el 3, salvo `CNL-27`, en el clásico | Construido, sin integrar |

**Pruebas:**

- **Paso 1:** entrar, salir, despegar y aterrizar, por turnos y con O4-5 y O4-6, para socios e invitados; aislamiento entre clubes y vaciado diario.
- **Paso 2:** la tabla de la regla completa, con los canales 1 y 8; el despegue en las cuatro combinaciones de socio e invitado; las respuestas de error; la migración con filas existentes, y restaurar una copia anterior.
- **Despegues simultáneos**, en PostgreSQL: dos sesiones de base de datos en dos hilos, llamando al servicio. Por HTTP no serviría: el servidor atiende las peticiones de una en una y la prueba pasaría también sin el bloqueo. Se comprueba que falla al quitarlo.
- **Pasos 3 y 4:** la misma tabla en funciones puras, el cambio de clave de las gafas, y un recorrido en el navegador con un analógico y un digital a la vez.

**Despliegue:** primero el servidor, y los pasos 3 y 4 juntos. Con solo el servidor, las aplicaciones actuales siguen igual que hoy. Mientras alguien use una versión anterior, su tecnología no se conoce y los demás ven interferencias posibles, sin bloqueo.

**Para volver atrás:** desplegar los frontales anteriores, que ignoran el dato nuevo y recuperan las gafas que se tenían. El servidor puede quedarse. La migración se puede deshacer, y solo se pierde la tecnología de quien esté en un canal.

## Lo que hace falta de otras personas

- Un piloto analógico y uno digital para la prueba en el campo, al terminar el paso 4.
