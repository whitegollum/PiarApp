# Pantalla de las webcams: requisitos

> **Fecha:** 2026-12-30 · **Estado:** borrador · **Prefijo:** `VIS` · **Siguiente paso:** aprobar

Es la parte que [webcams-requisitos.md](webcams-requisitos.md) dejó para definir aparte: **ver** las webcams. Cómo se reciben, se guardan y se borran las imágenes no cambia.

## Qué se quiere

Que un socio abra PiarApp y vea cómo está el campo antes de salir de casa: la última foto de cada webcam y a qué hora se hizo. Si quiere más, abre la cámara y ve cómo ha ido el día, el mes o el año en un vídeo corto.

Lo más importante es que **nadie tome una foto antigua por actual**. La línea del ranchito puede cortarse, y una foto de hace tres horas puede engañar a quien va a volar.

## Situación actual

Comprobado en el código el 2026-12-30, en la versión 2:

- **Las fotos y las animaciones ya se pueden pedir**, solo con sesión y siendo miembro activo del club, pero **ninguna pantalla las enseña**.
- **Un socio no puede saber qué cámaras tiene su club.** La lista existe, pero es solo para administradores e incluye datos de la recogida. Hace falta una consulta para socios.
- **La hora de la foto llega en una cabecera** que hoy la aplicación no lee.
- **En Inicio hay un botón «Cámara»** que abre el vídeo en directo del club (`rtsp_url`). Si no está configurado, dice que el club todavía no ha configurado la cámara, aunque tenga webcams enviando fotos.

## Comportamiento esperado

1. **Dado** un socio de un club con webcams, **cuando** abre Inicio, **entonces** ve la última foto de cada una, con su nombre y hace cuánto se hizo.
2. **Dado** que toca una foto, **cuando** se abre la pantalla de webcams, **entonces** la ve grande y puede elegir entre **Ahora**, **Día**, **Mes** y **Año**, y cambiar de cámara.
3. **Dado** que está viendo **Ahora**, **cuando** llega una foto nueva, **entonces** cambia sola, sin parpadeos ni perder el sitio.
4. **Dado** que elige **Día**, **Mes** o **Año**, **cuando** el vídeo está listo, **entonces** se reproduce ahí mismo, en bucle y con controles.
5. **Dado** que la cámara lleva más de 10 minutos sin enviar, **cuando** se ve su foto, **entonces** un aviso con icono y texto dice desde cuándo no hay fotos nuevas. La foto se sigue viendo.
6. **Dado** que una cámara no ha enviado nunca, o todavía no tiene vídeo, **entonces** se dice con un mensaje claro, y la otra cámara se ve con normalidad.
7. **Dado** que el móvil pierde la conexión, **entonces** se conserva la última foto con su hora, se avisa y hay un botón para reintentar.
8. **Dado** un club sin webcams, **entonces** Inicio queda como hoy.

## Requisitos

**P1** es imprescindible, **P2** importante.

### Inicio

- **VIS-1** (P1). Inicio muestra una tarjeta con la última foto de cada webcam activa, su nombre y hace cuánto se hizo.
- **VIS-2** (P1). Sin webcams activas, la tarjeta no aparece ni deja hueco.
- **VIS-3** (P1). Tocar una foto abre la pantalla de webcams en esa cámara.
- **VIS-4** (P1). La tarjeta no retrasa ni bloquea el resto de Inicio, ni siquiera si las fotos fallan.

### Pantalla de webcams

- **VIS-5** (P1). Tiene dirección propia, para poder volver atrás y guardarla, y se llega también desde el menú **Club**.
- **VIS-6** (P1). Se ve una cámara cada vez, a todo el ancho y sin recortar la foto. Con dos cámaras, se cambia de una a otra con un toque.
- **VIS-7** (P1). Ofrece cuatro vistas: **Ahora**, **Día**, **Mes** y **Año**. Se abre en **Ahora**.
- **VIS-8** (P1). Las animaciones se reproducen dentro de la pantalla, sin pasar a pantalla completa por su cuenta, en Android y en iPhone.
- **VIS-9** (P2). La foto se puede ampliar para ver un detalle, como la manga de viento.

### Hora y avisos

- **VIS-10** (P1). Toda foto lleva la hora a la que llegó, en la hora del club. Si no es de hoy, también el día.
- **VIS-11** (P1). Si la última foto tiene más de **10 minutos**, se avisa con icono y texto, no solo con color, en Inicio y en la pantalla.
- **VIS-12** (P1). El tiempo transcurrido avanza en pantalla aunque no lleguen fotos ni haya conexión.
- **VIS-13** (P1). Las animaciones dicen el periodo que cubren y hasta cuándo están actualizadas.

### Actualización y datos

- **VIS-14** (P1). Con la aplicación a la vista, la pantalla busca una foto nueva **cada minuto**, e Inicio, **cada 5 minutos**. En segundo plano no se pide nada; al volver, se actualiza.
- **VIS-15** (P1). Una foto solo se descarga si es más reciente que la que ya se ve.
- **VIS-16** (P1). Una animación solo se descarga cuando se elige, y no se vuelve a descargar al ir y volver entre vistas.
- **VIS-17** (P1). Ver las webcams no genera tráfico en el ranchito (`CAM-29`): se enseña lo que ya está en el servidor.

### Permisos

- **VIS-18** (P1). Solo los miembros activos del club ven sus webcams (`CAM-23`), y los superadministradores, como en el resto de PiarApp. Sin sesión, con un pase de invitado o desde otro club, no se obtiene nada.
- **VIS-19** (P1). La consulta para socios da solo el número, el nombre y la hora de la última foto de cada cámara activa. Nunca la dirección de recogida, su servidor ni sus errores.
- **VIS-20** (P1). Las fotos y los vídeos no se quedan guardados en la caché de la aplicación al cerrarla (`WEB-13`).

### Vídeo en directo

- **VIS-21** (P1). El botón «Cámara» de Inicio abre la pantalla de webcams si el club las tiene. Si no, hace lo de hoy.
- **VIS-22** (P1). Si el club tiene webcams y también vídeo en directo, este se sigue pudiendo ver desde la misma pantalla, con el nombre **En directo**.

### Fallos

- **VIS-23** (P1). Se distinguen cuatro situaciones: cargando, todavía sin imágenes, sin conexión y error del servidor con botón para reintentar.
- **VIS-24** (P1). El fallo de una cámara, o de una vista, no afecta a las demás.

## Datos que gastaría el socio

Cálculo con las fotos de 300 KB supuestas en los requisitos de las webcams. Las reales pueden ser mayores y se medirán en la prueba de 48 horas.

| Uso | Datos aproximados |
|---|---|
| Abrir Inicio con dos webcams | 0,6 MB |
| Dejar Inicio abierto una hora | Hasta 8 MB |
| Dejar **Ahora** abierto una hora, con una cámara | Hasta 18 MB |
| Ver una animación | Sin conocer: se medirá en la prueba |

Pedir la foto cada minuto también en Inicio gastaría unos 36 MB por hora. Por eso se propone cada 5 minutos.

## Se da por hecho cuando

- [ ] En un Android y en un iPhone, un socio ve en Inicio las dos webcams y abre las cuatro vistas de cada una
- [ ] Con la pantalla abierta, una foto nueva aparece sola en menos de 2 minutos desde que llega al servidor
- [ ] Con una cámara apagada, a los 11 minutos se ve el aviso en Inicio y en la pantalla, y desaparece solo al volver
- [ ] En modo avión se conserva la foto, sigue avanzando el tiempo transcurrido y se avisa de la falta de conexión
- [ ] Con la aplicación en segundo plano 10 minutos, no sale ninguna petición
- [ ] Entrar y salir tres veces de **Día** descarga el vídeo una sola vez
- [ ] Un socio de otro club, un usuario sin sesión y un socio desactivado no obtienen ni la lista ni las imágenes
- [ ] La respuesta para socios no contiene ningún dato de la recogida
- [ ] Un club sin webcams ve Inicio igual que antes, y su vídeo en directo funciona
- [ ] Se maneja con teclado, y un lector de pantalla dice el nombre de la cámara, la hora y el aviso
- [ ] `FUNCTIONAL_SPECS.md` cuenta la pantalla

## Riesgos

| Riesgo | Qué se hace |
|---|---|
| Alguien decide ir a volar con una foto antigua | Hora siempre visible y aviso a los 10 minutos (VIS-10 a VIS-12) |
| Las fotos de la Reolink pesan más de lo previsto y gastan datos del socio | Medirlas en la prueba. Si pasan de 500 KB, el diseño estudiará una versión reducida para Inicio |
| Los vídeos son demasiado grandes para el móvil | Medirlos en la prueba. Si pasan de 20 MB, se reduce su tamaño antes de publicar la pantalla |
| Las fotos de noche salen negras | Se enseñan igual. La hora explica el motivo |

## Fuera de alcance

- El frontal clásico.
- Buscar la foto de un día y una hora concretos, y descargar o compartir fotos y vídeos.
- Ver las webcams sin ser socio, también en la pantalla del pase de invitado.
- Avisos por correo o al móvil cuando una cámara deja de enviar (retirado en `CAM-26`).
- Dar de alta o editar cámaras desde PiarApp (`CAM-27`).

## Decisiones tomadas

| N.º | Decisión | Fecha |
|---|---|---|
| V-1 | La pantalla se hace en la versión 2 | 2026-12-30 |
| V-2 | Solo ven las webcams los socios activos. Viene de D-5, en los requisitos de las webcams | 2026-12-30 |

## Decisiones pendientes

**Aprobar este documento acepta las propuestas**, salvo que se diga otra cosa.

| N.º | Pregunta | Propuesta | ¿Impide seguir? |
|---|---|---|---|
| V-3 | ¿Dónde se ven? | En Inicio, y en una pantalla propia con las animaciones | Sí |
| V-4 | ¿Cada cuánto se actualizan? | Cada minuto en la pantalla y cada 5 en Inicio, por los datos del móvil | Sí |
| V-5 | ¿A partir de cuándo se avisa de que una foto es antigua? | 10 minutos | Sí |
| V-6 | ¿Qué pasa con el botón «Cámara» y el vídeo en directo? | El botón abre las webcams, y el directo queda dentro como una vista más | Sí |
