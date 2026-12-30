# Pantalla de las webcams: diseño técnico

> **Fecha:** 2026-12-30 · **Estado:** aprobado el 2026-12-30 · **Requisitos:** [webcams-pantalla-requisitos.md](webcams-pantalla-requisitos.md) (`VIS-1` a `VIS-24`)

## Resumen

- **Una consulta nueva y ligera** dice a los socios qué webcams hay y a qué hora llegó su última foto. Es lo único que se repite cada minuto; la foto se descarga solo si hay otra más nueva.
- **Las fotos y los vídeos** salen del endpoint que ya existe. La aplicación los descarga con la sesión y los enseña desde la memoria.
- **Una pantalla nueva**, `/clubes/{id}/webcams`, y **una tarjeta en Inicio**, que comparten la lógica de horas y avisos.
- **Sin cambios en la base de datos**, sin variables nuevas y sin dependencias nuevas.
- **Corrige un fallo que ya está en `main`:** los vídeos pueden verse desde otra cuenta en el mismo navegador durante 10 minutos (ver [Caché](#caché)).

## Piezas

| Pieza | Dónde | Qué hace |
|---|---|---|
| Consulta para socios | `backend/app/routes/camaras.py` | Ruta `GET …/camaras/ultimas`, y vídeos sin caché |
| Esquemas | `backend/app/schemas/camara.py` | `WebcamResponse` y `WebcamsResponse` |
| Cliente de la API | `frontend-v2/src/lib/api.ts` | `api.archivo`: como `api.blob`, pero devuelve también la hora de la cabecera y admite más espera y cancelar |
| Reglas de hora y aviso | `frontend-v2/src/lib/webcams.ts` (nuevo) | Funciones puras: texto de la hora, antigüedad y qué aviso toca |
| Foto que se actualiza | `frontend-v2/src/components/Webcam.tsx` (nuevo) | Descarga, cambia y libera la foto. La usan la tarjeta y la pantalla |
| Pantalla | `frontend-v2/src/pages/Webcams.tsx` (nuevo) | Cámaras, vistas y vídeos. Se carga con `lazy` |
| Tarjeta y botón | `frontend-v2/src/pages/Inicio.tsx` | Las fotos en Inicio y el botón «Cámara» |
| Ruta y menú | `App.tsx`, `components/Marco.tsx`, `pages/Mas.tsx` | Ruta `webcams` y entrada «Webcams» en **Club**, solo si hay |

## API

| Ruta | Quién puede | Devuelve |
|---|---|---|
| `GET /api/clubes/{club_id}/camaras/ultimas` (nueva) | Miembros activos y superadministradores (`requiere_miembro`) | Las cámaras activas y la hora de su última foto |
| `GET /api/clubes/{club_id}/camaras/{numero}/imagen` | Los mismos, sin cambios | La foto o el vídeo. Cambia solo la caché de los vídeos |

```json
{
  "ahora": "2026-12-30T16:53:10Z",
  "zona_horaria": "Europe/Madrid",
  "camaras": [
    { "numero": 1, "nombre": "Pista", "ultima_imagen_en": "2026-12-30T16:52:07Z" },
    { "numero": 2, "nombre": "Cielo", "ultima_imagen_en": null }
  ]
}
```

- **`ahora`** es la hora del servidor. El tiempo transcurrido se calcula con ella: un móvil con el reloj atrasado no puede hacer pasar por actual una foto antigua.
- **`zona_horaria`** hace falta porque hoy no se envía al frontal, y la hora se enseña en la del club (`VIS-10`). Si estuviera mal escrita, el servidor responde `Europe/Madrid`: el navegador falla con una zona que no existe.
- **`ultima_imagen_en`** sale de `camaras_service.ultima_imagen`, la misma función que elige la foto. Leer solo el campo de la base de datos daría la hora de una foto que la limpieza ya ha borrado.
- **La ruta actual `GET …/camaras` no cambia**: es de administradores y lleva datos de la recogida (`VIS-19`).
- **Sin `CAMARAS_DIR`**, o sin cámaras activas, la lista va vacía y la aplicación queda como hoy.

| Situación | Respuesta |
|---|---|
| Sin sesión, también con un pase de invitado | 401 |
| No es miembro activo del club | 403 |
| Club sin webcams | 200 con la lista vacía |

### Caché

Hoy los vídeos se envían con `Cache-Control: private, max-age=600`. Se ha comprobado con Edge que, durante ese tiempo, el navegador entrega el vídeo guardado **a otra cuenta que inicie sesión en el mismo navegador**, sin preguntar al servidor. Incumple `CAM-23`.

Pasan a `private, no-store`, como la foto. No se gasta más en el uso normal, porque la pantalla conserva en memoria los vídeos ya vistos (`VIS-16`). Al salir de la pantalla y volver, sí se descargan otra vez.

El *service worker* no guarda nada de `/api`, y sigue así (`VIS-20`).

## Cómo se actualiza una foto

1. Se pide `ultimas` al abrir, después cada minuto en la pantalla o cada 5 en Inicio, y al volver a la aplicación. Lo hacen `useApi` y `useSondeo`, que ya existen y paran en segundo plano (`VIS-14`).
2. Se compara `ultima_imagen_en` con **el valor de la consulta que provocó la última descarga**. Si no es posterior, no se descarga nada (`VIS-15`). No se compara con la cabecera de la foto, que no lleva fracciones de segundo: siempre parecería haber otra más nueva.
3. Se descarga con `api.archivo`, se decodifica fuera de la vista y entonces se cambia. Así no parpadea. La anterior se libera de la memoria.
4. La hora que se enseña es la de la cabecera `Last-Modified` de **esa** foto, no la de la consulta: entre las dos ha podido llegar otra.
5. Si la descarga falla, se queda la foto que había, con su hora.

El tiempo transcurrido se recalcula en pantalla cada 30 segundos, sin pedir nada (`VIS-12`).

## Qué aviso se enseña

Lo decide una función pura, por este orden:

| Situación | Se ve |
|---|---|
| La última consulta falló por falta de conexión | La foto que hubiera, su hora y «Sin conexión: puede haber fotos más nuevas» |
| La última consulta o descarga falló en el servidor | Lo mismo, con el mensaje del error y **Reintentar** |
| La cámara no ha enviado nunca | «Esta cámara todavía no ha enviado ninguna imagen» |
| Última foto de hace más de 10 minutos | La foto y «Sin fotos nuevas desde las 16:52», con icono |
| Normal | La foto y «Hace 1 minuto · 16:52» |

- **Primero la conexión, y después la cámara.** Sin cobertura en el móvil, la foto también envejece, y culpar a la cámara sería falso.
- En Inicio la foto puede tener hasta unos 7 minutos entre consultas. Queda por debajo del límite de 10, así que no salta en falso.
- El texto del aviso no cambia cada minuto, para que un lector de pantalla no lo repita.

## Pantallas

Solo cambia la versión 2.

### Pantalla de webcams

- **Dirección:** `/clubes/{id}/webcams?camara=2`. Sin parámetro, o con uno no válido, la primera.
- **De arriba abajo:** título, selector de cámara si hay dos, vistas (**Ahora**, **Día**, **Mes**, **Año** y, si el club tiene `rtsp_url`, **En directo**), su hora o su periodo, el aviso si lo hay, y la foto o el vídeo. La hora y el aviso van antes que la foto porque, en una pantalla ancha, debajo quedarían fuera de la vista. Se usan los componentes `Seg` y `Chips`.
- **Foto:** a todo el ancho y con su proporción real. Al tocarla se ve a tamaño completo y se puede desplazar (`VIS-9`).
- **Vídeo:** `controls`, `muted`, `loop` y `playsInline`, para que el iPhone no pase a pantalla completa. Empieza solo, salvo que el sistema pida menos movimiento.
- **El estilo común de `video`** obliga a 16:9. Aquí se usa la proporción del propio vídeo.
- **Periodo:** «Últimas 24 horas», «Últimos 30 días» o «Último año», más «hasta el 30 dic, 16:52», que sale de la cabecera (`VIS-13`).
- **En directo** reutiliza `components/Camara.tsx`. Es del club, no de una cámara, y al elegirlo se oculta el selector.

### Vídeos

- Se descargan enteros, al elegir la vista, y quedan en memoria por cámara y vista hasta salir de la pantalla.
- **Espera de 3 minutos** en lugar de los 20 segundos normales, que cuentan también la descarga: con mala cobertura se cortaría siempre. Mientras, se ve «Cargando el vídeo…».
- Al salir de la pantalla se cancela la descarga en curso.
- Hoy, si el tiempo se agota a mitad de la descarga, el error sale en inglés. `api.archivo` lo convierte en un `ApiError` legible (`WEB-4`).

### Inicio

- **La tarjeta va debajo de la del viento y los canales.** Así, cuando aparece, no desplaza los botones de volar mientras alguien los pulsa (`VIS-4`).
- Dos fotos en paralelo en proporción 16:9, recortadas, con nombre, hora y aviso. Cada una enlaza a su cámara.
- Mientras se carga la consulta no se enseña nada: solo aparece si hay webcams (`VIS-2`).
- **Botón «Cámara»:** si hay webcams, abre la pantalla. Si no, o si la consulta ha fallado, hace lo de hoy (`VIS-21`).

## Constitución

| Regla | Cómo se cumple, o qué excepción se pide |
|---|---|
| `ORG-3`, `ORG-4`, `ORG-5` | Club en la ruta, filtro por `club_id` y permiso con `requiere_miembro` |
| `API-4` | Esquema propio: ningún dato de la recogida puede salir por accidente |
| `API-9` | Sin paginar: la base de datos no admite más de 2 cámaras. Igual que la lista actual |
| `WEB-1`, `WEB-4` | Todo pasa por `lib/api.ts`, con errores legibles |
| `WEB-5`, `WEB-6`, `WEB-12` | `useApi`, los cuatro estados y `useSondeo`, solo con la aplicación a la vista |
| `WEB-13` | Nada de `/api` en el *service worker* |
| `WEB-15` | Horas y avisos en funciones puras, con pruebas |
| `UX-7`, `UX-8` | Texto alternativo con cámara y hora, foco visible, zonas de 44 px, y avisos con icono y texto |
| `CAM-23`, de las webcams | No se crean direcciones públicas ni con clave en la URL para los vídeos |

No se pide ninguna excepción.

## Qué se ha probado

| Prueba | Resultado |
|---|---|
| Vídeo descargado con la sesión y reproducido desde la memoria, en un navegador Chromium | Se reproduce dentro de la página y se puede saltar a cualquier punto |
| Leer `Last-Modified` desde la aplicación | Correcto |
| Pedir el mismo vídeo con otra cuenta en el mismo navegador, con la caché de hoy, en Edge | **Se entrega el guardado, sin preguntar al servidor** |
| Lo mismo con `no-store` | Se pregunta siempre, y responde 403 |
| Agotar el tiempo a mitad de una descarga | Error en inglés: «signal timed out» |
| Hora en la zona del club | Correcta, también al cambiar de día. Una zona mal escrita hace fallar al navegador |

**Falta por probar:**

- **El vídeo desde la memoria en un iPhone real.** Es la mayor duda del diseño. Se mira al terminar el paso 2, antes de integrarlo. Si fallara, habría que dar al vídeo una dirección temporal, y eso obliga a revisar `CAM-23` y a volver a aprobar.
- **El tamaño de los vídeos con fotos reales.** Si alguno pasa de 20 MB, se baja su calidad o su tamaño en `animaciones_service.py` antes de integrar el paso 2.
- **El peso real de las fotos.** Si pasa de 500 KB, se añade una versión reducida para Inicio en el paso 3.

## Orden de construcción

Cada paso es una rama y un PR, con sus pruebas:

| Paso | Qué se entrega | Cubre | Estado |
|---|---|---|---|
| 1 | **Consulta para socios**, y vídeos sin caché | `VIS-18` a `VIS-20` | Hecho, integrado en `main` ([PR 19](https://github.com/whitegollum/PiarApp/pull/19)) |
| 2 | **Pantalla de webcams**, con su entrada en el menú Club | `VIS-5` a `VIS-17`, `VIS-22` a `VIS-24` | Hecho, integrado en `main` ([PR 22](https://github.com/whitegollum/PiarApp/pull/22)). **Falta** medir las fotos y los vídeos reales con un día completo, y probarlo en un iPhone y un Android |
| 3 | **Tarjeta y botón en Inicio**, y `FUNCTIONAL_SPECS.md` | `VIS-1` a `VIS-4`, `VIS-21`, y `VIS-10` a `VIS-12`, `VIS-14` y `VIS-15` en Inicio | Construido en la rama `feat/webcams-inicio`, sin integrar. **Falta** medir el peso real de las fotos: si pasa de 500 KB, hay que añadir la versión reducida |

**Pruebas:**

- **Paso 1:** permisos (sin sesión, otro club, desactivado, socio y superadministrador), que la respuesta tenga exactamente esos campos, zona mal escrita, sin `CAMARAS_DIR`, foto borrada por la limpieza, y la caché de los vídeos.
- **Pasos 2 y 3:** pruebas de `lib/webcams.ts` (cada aviso, el límite exacto de 10 minutos, el cambio de día y de hora, y el reloj del móvil desajustado) y recorrido en el navegador con un servidor de prueba, contando las peticiones. En Android y iPhone lo comprueba una persona.

El paso 1 se despliega antes que los otros dos. Si la versión 2 llega antes que el backend, la consulta da 404 y la aplicación se comporta como hoy.

**Para volver atrás:** desplegar la versión 2 anterior. La consulta nueva puede quedarse: no la usa nadie más. No hay datos que deshacer.

## Lo que hace falta de otras personas

- El tamaño de las fotos y de los vídeos de la prueba de 48 horas.
- Un iPhone y un Android para la comprobación del paso 2.
