# Origen de cada webcam: requisitos

> **Fecha:** 2026-12-30 · **Estado:** aprobado el 2026-12-30, y ampliado ese día con la ayuda del FTP (`ORI-17`, `ORI-18`), a petición de la persona responsable · **Prefijo:** `ORI` · **Siguiente paso:** construir según el [diseño técnico](webcams-origen-diseno-tecnico.md)

Completa [webcams-requisitos.md](webcams-requisitos.md). Sigue habiendo **dos cámaras como máximo**.

## Qué se quiere

Que un administrador elija en PiarApp, para cada una de las dos cámaras, de dónde salen sus fotos: **desactivada**, **FTP** o **HTTP**. Una sola opción cada vez, para que no se mezclen las fotos de dos sitios.

También que las dos cámaras se vean siempre en la configuración. Hoy una cámara puede estar enviando fotos sin que nada en la aplicación lo diga.

## Situación actual

Comprobado en el código el 2026-12-30, y en el VPS con los datos que dio la persona responsable:

- **FTP y HTTP pueden funcionar a la vez en la misma cámara.** Lo permitía `CAM-36`, pensando en dos vías para una sola cámara. Si son dos cámaras distintas, sus fotos se mezclan en «Ahora» y en los vídeos.
- **Una cámara se da de alta en dos sitios:** en el servidor FTP y en PiarApp, los dos con órdenes en el VPS. Si falta la segunda, las fotos llegan y se quedan esperando. Ha pasado: la cámara 2 tenía 214 fotos en la entrada y no estaba dada de alta en PiarApp.
- **La pantalla de configuración solo enseña las cámaras dadas de alta y activas.** No se puede desactivar una desde PiarApp, y una desactivada tampoco se podría volver a activar.
- **Cada número de cámara es único en toda la instalación**, no en cada club.

## Comportamiento esperado

1. **Dado** un administrador del club, **cuando** abre Configuración → Campo, **entonces** ve sus cámaras, también las desactivadas, con su origen y la hora de su última foto.
2. **Dado** que elige **FTP**, **entonces** solo se archivan las fotos que esa cámara envía, y ve con qué usuario y a qué carpeta debe enviarlas.
3. **Dado** que elige **HTTP**, **entonces** escribe la dirección, la prueba y la guarda. Desde ese momento solo se archivan las fotos recogidas de ella.
4. **Dado** que elige **HTTP** sin ninguna dirección guardada, **entonces** no se aplica el cambio hasta que la escriba, y el origen anterior sigue funcionando.
5. **Dado** que elige **Desactivada**, **entonces** los socios dejan de verla en menos de un minuto, y no se archiva nada suyo. Sus fotos anteriores se conservan.
6. **Dado** que vuelve a activarla, **entonces** recupera sus fotos anteriores y, si es HTTP, la dirección que tenía.
7. **Dado** un superadministrador y un número de cámara sin club, **cuando** abre la configuración de un club, **entonces** puede asignárselo con un nombre y un origen, sin entrar en el VPS.
8. **Dado** que una cámara FTP o HTTP lleva más de 10 minutos sin fotos nuevas, **entonces** la configuración lo dice, con la hora de la última.

## Requisitos

**P1** es imprescindible, **P2** importante.

### Elegir el origen

- **ORI-1** (P1). Cada cámara tiene un único origen: **desactivada**, **FTP** o **HTTP**. No pueden estar dos activos a la vez, ni desde la pantalla ni desde la API.
- **ORI-2** (P1). El origen se cambia en la versión 2, en Configuración → Campo, sin entrar en el VPS ni reiniciar nada. Se aplica en menos de un minuto.
- **ORI-3** (P1). Solo se archivan las fotos del origen elegido. Las que lleguen por la otra vía se descartan, y no ocupan sitio.
- **ORI-4** (P1). No se puede elegir **HTTP** sin una dirección válida guardada. Hasta entonces sigue el origen anterior.
- **ORI-5** (P1). La dirección HTTP se conserva al pasar a FTP o a desactivada. Se borra solo con **Quitar**, que no está disponible mientras el origen sea HTTP.
- **ORI-6** (P1). Con **FTP**, se enseña el usuario y la carpeta que debe usar la cámara, pero no la contraseña. Esta se sigue creando y cambiando en el VPS.

### Desactivar

- **ORI-7** (P1). Una cámara desactivada no se archiva, no se recoge y no sale en ninguna pantalla de los socios.
- **ORI-8** (P1). Cambiar el origen o desactivar **no borra las fotos ya guardadas**. Siguen contando para el espacio y pasando por la limpieza diaria.
- **ORI-9** (P1). Antes de desactivar o de cambiar de origen se pide confirmación, y se explica qué pasa. Si el origen nuevo es otra cámara física, los vídeos tendrán fotos de las dos hasta que las antiguas salgan del periodo.

### Ver y asignar

- **ORI-10** (P1). El administrador ve todas las cámaras de su club, también las desactivadas, con su origen y la hora de su última foto. Si pasan 10 minutos sin fotos en una activa, se avisa con icono y texto.
- **ORI-11** (P1). Un **superadministrador** puede asignar a un club un número de cámara libre, con nombre y origen, desde PiarApp. Si ese número tiene fotos esperando en la entrada FTP, se le dice antes cuántas hay. Con origen FTP se archivan al asignarla; con otro, se descartan.
- **ORI-12** (P1). Un administrador que no es superadministrador no puede asignarse un número libre: las fotos que esperan podrían ser de otro club.
- **ORI-13** (P2). El administrador del club puede cambiar el nombre de sus cámaras.

### Ayuda para el FTP

- **ORI-17** (P1). Junto a cada cámara, un superadministrador puede abrir una **ventana de ayuda** con los comandos que hay que ejecutar en el servidor, ya escritos para esa cámara y con un botón para copiarlos: crear su contraseña, cambiarla y ver si llegan sus fotos. También sale con un número todavía sin asignar. PiarApp solo los enseña: no los ejecuta ni conoce la contraseña.
- **ORI-18** (P1). La misma ventana da los datos que hay que escribir en la cámara: servidor, puerto, modo pasivo, usuario, carpeta e intervalo. El administrador del club ve estos datos, y que la contraseña se pide a un superadministrador, pero no los comandos.

### Permisos y compatibilidad

- **ORI-14** (P1). Los socios no ven ni cambian el origen, el nombre del servidor ni los datos del FTP.
- **ORI-15** (P1). Al actualizar, cada cámara conserva lo que tenía: HTTP si la recogida estaba activa, FTP si no, y desactivada si lo estaba. Si una tenía las dos vías a la vez, queda en HTTP.
- **ORI-16** (P1). Las órdenes del VPS para dar de alta y listar cámaras siguen funcionando, y la lista enseña el origen.

## Qué cambia de lo ya aprobado

Anotado en [webcams-requisitos.md](webcams-requisitos.md):

| Requisito | Cambio |
|---|---|
| `CAM-35` | «Activar o parar la recogida» pasa a ser elegir el origen (`ORI-1`) |
| `CAM-36` | La recogida funciona solo con origen HTTP. Dos vías a la vez en una cámara deja de ser posible |
| `CAM-27` | Asignar, renombrar y desactivar pasan a hacerse en PiarApp. La contraseña del FTP sigue en el VPS |

## Se da por hecho cuando

- [ ] Con origen FTP y una dirección HTTP guardada que funciona, en 5 minutos no se archiva ninguna foto recogida
- [ ] Con origen HTTP y la cámara enviando por FTP, en 5 minutos no se archiva ninguna foto del FTP, y la entrada no crece
- [ ] Al desactivar una cámara, un socio deja de verla en menos de un minuto; al activarla, vuelve con sus fotos anteriores
- [ ] Elegir HTTP sin dirección no cambia nada, tampoco por la API
- [ ] Un superadministrador asigna una cámara desde PiarApp con fotos esperando, y en un minuto se ven
- [ ] Un administrador del club recibe un rechazo al intentar asignarse un número libre, y un socio, al intentar cambiar un origen
- [ ] Con solo la ventana de ayuda, un superadministrador crea la contraseña de una cámara en el VPS, la configura y ve llegar la primera foto
- [ ] Al actualizar el VPS, la cámara que ya funcionaba sigue archivando sin tocar nada

## Riesgos

| Riesgo | Qué se hace |
|---|---|
| Se elige el origen equivocado y se pierden fotos de la otra vía | Confirmación antes de cambiar (`ORI-9`), y aviso si pasan 10 minutos sin fotos (`ORI-10`) |
| La cámara sigue enviando por FTP aunque esté en HTTP o desactivada | Se descartan (`ORI-3`), pero gastan datos de la línea. La pantalla recuerda apagar el envío en la cámara |
| Las fotos ya guardadas de la cámara 1 son una mezcla de dos sitios | No se separan. Salen del vídeo del día en 24 horas, pero algunas pueden quedar en los del mes y el año |

## Fuera de alcance

- Una tercera cámara.
- Usar FTP y HTTP a la vez en una cámara, o pasar de una a otra solo si la primera falla.
- Crear o cambiar la contraseña del FTP desde PiarApp: el servidor FTP está aislado a propósito (`CAM-21`). En su lugar, la ayuda da los comandos (`ORI-17`).
- Pasar una cámara de un club a otro, y borrar su histórico.
- El frontal clásico.

## Decisiones tomadas

| N.º | Decisión | Fecha |
|---|---|---|
| D-1 | El límite sigue en dos cámaras | 2026-12-30 |
| D-2 | En la aplicación se elige, para cada cámara, entre desactivada, FTP y HTTP | 2026-12-30 |
| D-3 | Solo un superadministrador asigna una cámara libre a un club. Después la gestiona el administrador del club | 2026-12-30 |
| D-4 | Al cambiar de origen se conservan las fotos guardadas | 2026-12-30 |
| D-5 | La contraseña del FTP se sigue creando en el VPS, para no cambiar la arquitectura. PiarApp enseña los comandos en una ventana de ayuda | 2026-12-30 |
