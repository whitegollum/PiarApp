# Webcams del ranchito: análisis y requisitos

> **Fecha:** 2026-12-30 · **Estado:** aprobado el 2026-12-30 · **Prefijo:** `CAM` · **Siguiente paso:** construir según el [diseño técnico](webcams-diseno-tecnico.md)

## Qué se quiere

Que PiarApp muestre las webcams del ranchito. Las imágenes llegarán por dos vías:

1. **Primaria: las cámaras envían.** Cada cámara sube una imagen por minuto a un servidor FTP nuestro, que la guarda en una carpeta. Se conservan todas durante un día y una selección hasta un año.
2. **Secundaria: PiarApp recoge.** El administrador del club configura la dirección (URL) de la imagen de una cámara, y el VPS la descarga cada minuto con una tarea programada.

Las dos vías acaban en el mismo sitio: mismas comprobaciones, mismo archivo, misma limpieza y mismas animaciones.

Aquí se trata de recibir, guardar, borrar y entregar las imágenes y sus animaciones. De las pantallas, solo se incluye la de configurar la recogida; las de ver las cámaras se definirán aparte. Lo que ya existe, un vídeo en directo por club (`rtsp_url`), no cambia.

## Conclusiones

- **Es viable** con un contenedor más en el VPS. El servidor FTP será **propio, en Python**, y solo admitirá subidas.
- **Cabe en el VPS:** unos **2 GB para las dos cámaras** y todo el año, porque lo antiguo se va aligerando. Guardar todos los minutos del año serían 315 GB.
- **Las imágenes solo salen por un endpoint nuevo de la API**, que da la más reciente o una animación del último día, del mes o del año.
- **El 3G se está apagando en España.** Basta para dos cámaras, pero el router tendrá que funcionar con 4G.
- **Se da por hecho que las dos cámaras suben fotos por FTP cada 60 segundos.** En la Reolink E540 es muy probable. En la Ctronics no se ha podido confirmar, y se verá en la prueba.
- **La recogida por URL exige que el VPS pueda llegar a la cámara.** Con un router móvil no suele ser posible sin preparar algo en el ranchito, así que el FTP sigue siendo la vía principal.

## Cómo funcionaría

```
Ranchito                      VPS
Cámara ──FTP, cada 60 s──►  Servidor FTP ──►  Entrada (carpeta 1 o 2, según la cámara)
                            Recogida por URL ──►  │
                            (tarea cada minuto)   │  PiarApp valida, pone la hora y archiva
                                                  ▼
                                              Archivo  1 o 2/año/mes/día/hora.jpg
                                                  │  aligerado y borrado diarios
                                                  ▼
                                              Endpoint de PiarApp ──► socios
                                              (última imagen o animación)
```

Se separan **entrada** y **archivo** por tres motivos:

- Cada marca nombra los archivos a su manera, y algunas pueden repetir siempre el mismo nombre.
- Lo que llega de internet no debe mostrarse sin comprobar antes que es una imagen.
- Si PiarApp está parado, las imágenes esperan en la entrada y no se pierden.

## Análisis

### Las cámaras

| | Reolink E540 | Ctronics MCTIPC-710C, con O-KAM |
|---|---|---|
| FTP | **Sí**, según la ficha oficial | **Sin confirmar.** El manual de una 710C lo menciona, pero esa usa la aplicación Ctronics Pro, no O-KAM: puede ser otro aparato con el mismo nombre |
| Foto cada 60 segundos | **Probable.** Reolink permite intervalos desde 2 segundos y solo excluye las de batería y algunos modelos, entre los que no aparece esta | **Dudoso.** Un manual de otras Ctronics habla de captura programada por FTP; una guía de otro modelo dice que solo sube al detectar movimiento |
| A tener en cuenta | Es motorizada y **sigue a las personas**. Hay que desactivarlo y fijar la posición, o el encuadre dejará de ser una panorámica | Los manuales la describen como cámara de interior |

La Reolink es de 5 megapíxeles: sus fotos pueden pasar de los 300 KB supuestos. El límite de 10 GB aguanta hasta 1 MB por imagen.

**Decidido:** se cuenta con que la Ctronics puede subir fotos programadas por FTP. Se comprueba en la prueba de 48 horas.

### Espacio en disco

Una imagen por minuto son 1.440 al día y **525.600 al año** por cámara.

| Tamaño de la imagen | Al día | 30 días | 1 año | Subida media |
|---|---|---|---|---|
| 150 KB | 0,2 GB | 6,5 GB | 79 GB | 20 kbit/s |
| **300 KB** | **0,4 GB** | **13 GB** | **158 GB** | **40 kbit/s** |
| 500 KB | 0,7 GB | 22 GB | 263 GB | 67 kbit/s |
| 1 MB | 1,4 GB | 43 GB | 526 GB | 133 kbit/s |

Se multiplica por el número de cámaras. Los 300 KB son una suposición para una imagen de 1080p: **hay que medirlo con la cámara real**, de día y de noche.

**Decidido: conservación por tramos.** Guardar todos los minutos del año, 315 GB con dos cámaras, no cabe en los 20 GB libres del VPS. Lo antiguo se va aligerando:

| Antigüedad | Qué se conserva | Imágenes por cámara |
|---|---|---|
| Último día | Una por minuto | 1.440 |
| Los 7 días siguientes | Una por hora | 168 |
| Hasta completar el año (357 días) | 5 al día | 1.785 |
| **Total** | | **3.393** |

| Tamaño de la imagen | Las dos cámaras, todo el año | Pico, antes del aligerado diario |
|---|---|---|
| 150 KB | 1,0 GB | 1,4 GB |
| **300 KB** | **2,0 GB** | **2,9 GB** |
| 1 MB | 6,8 GB | 9,7 GB |

Con un límite de **10 GB** cabe incluso con imágenes de 1 MB, y quedan otros 10 GB para PiarApp.

El aligerado **no se puede deshacer**: pasado el primer día, el detalle por minuto se pierde. Tampoco reduce los datos móviles, porque las cámaras siguen subiendo una imagen por minuto.

### Servidor FTP

**Decidido: un servidor propio en Python**, en un contenedor aparte. Se apoya en `pyftpdlib`, una biblioteca que ya resuelve el protocolo FTP. Nuestro código se limita a las reglas:

- **Solo se puede subir.** No se puede descargar, listar, navegar, renombrar ni borrar.
- La carpeta de destino, **1** o **2**, indica de qué cámara es la imagen. Cada cámara tiene su usuario, que solo puede subir a la suya.
- Hay límites de tamaño, de espacio y de intentos de acceso.

Es código nuestro expuesto a internet, así que hay que mantenerlo al día. A cambio hace solo lo que necesitamos, y su contenedor no tiene acceso al histórico, a la base de datos ni al resto de PiarApp.

### Red

- **Traefik no interviene.** En este despliegue solo publica webs. El servidor FTP necesita puertos propios abiertos en el VPS: el **21** y un rango pequeño para datos, por ejemplo **50000-50019**.
- **Hay que abrirlos en dos sitios:** en el cortafuegos del VPS y, si lo hay, en el del proveedor.
- **En el ranchito no se abre nada.** Las cámaras inician la conexión, en modo pasivo, y por eso funciona a través del router móvil y sin IP fija. Es la gran ventaja frente a la segunda vía, que tendría que entrar desde fuera.
- **El 3G da de sobra en velocidad:** dos cámaras suben unos 80 kbit/s de media. En datos son **26 GB de subida al mes** con imágenes de 300 KB, sin coste extra en la tarifa.
- **La descarga sí cuesta, y aquí es pequeña.** Al subir una imagen, a la cámara solo le llegan confirmaciones y órdenes. Se estima en unos **0,5 GB al mes**. Es un cálculo, no una medida: se comprueba en la prueba.
- **Que los socios miren las cámaras no gasta datos del ranchito:** las imágenes salen del VPS.
- **El 3G tiene fecha de caducidad.** Vodafone lo retira desde 2022, y MasOrange prevé terminar el 31 de diciembre de 2027. Sobre Movistar las fuentes no coinciden: unas lo dan por completado en 2025 y otras, para 2027. Hay que saber el operador y si el router admite 4G. Si no, habrá que cambiarlo.
- Conviene un nombre propio, como `ftp.cerdosvoladores.org`, para cambiar de servidor sin tocar las cámaras.

### Seguridad

**Decidido: FTP, sin cifrar.** La contraseña y las imágenes viajan en claro, y alguien que escuche la conexión podría leerlas. El daño está acotado: con esa contraseña solo se pueden subir imágenes falsas a la carpeta de una cámara. Por eso cada contraseña es aleatoria y no se usa en ningún otro sitio.

### Animaciones

Se hacen con las imágenes que se conservan, sin guardar nada más:

| Animación | Con qué imágenes | Duración aproximada |
|---|---|---|
| Último día | Una por minuto de las últimas 24 horas: 1.440 | 60 segundos |
| Mes | 5 al día de los últimos 30 días: 150 | 13 segundos |
| Año | 5 al día de los últimos 365 días: 1.825 | 76 segundos |

Son vídeos MP4. Un GIF de 1.440 imágenes pesaría demasiado para un móvil. La del último día incluye la noche; las otras dos solo tienen imágenes entre las 8 y las 18 h.

### Recogida por URL

- **Hay que poder llegar a la cámara desde internet.** Las líneas móviles suelen compartir una dirección entre muchos clientes, y entonces no se puede entrar desde fuera, ni abriendo puertos en el router. Hay tres salidas: que el operador dé una IP pública, una red privada (VPN) entre el ranchito y el VPS, o que la cámara publique su imagen en un servicio con dirección web.
- **Abrir una cámara a internet es un riesgo** para la propia cámara. Si se necesita entrar, es mejor la VPN.
- **La cámara tiene que dar una foto JPEG por web** (`http` o `https`). Las direcciones `rtsp://` son de vídeo y no valen. Reolink ofrece fotos por web en muchos modelos; hay que comprobarlo en la E540. En la Ctronics no se sabe.
- **Los datos son parecidos a los del FTP.** La imagen sale del ranchito como subida, que no tiene coste extra. La descarga se estima también en unos 0,5 GB al mes.
- **Usar las dos vías a la vez en una cámara** mezcla las fotos si son de dos cámaras distintas. `ORI-1` lo impide.
- **El VPS visita la dirección que alguien escribe.** Hay que impedir que se use para llegar a la base de datos o a otros servicios internos.

### Encaje en PiarApp

Revisado en el código el 2026-12-30:

- **`/uploads` es público, sin sesión.** Las imágenes de las cámaras no pueden ir ahí si solo deben verlas los socios.
- **La copia de seguridad es un JSON de la base de datos.** Guardar una fila por imagen la engordaría en medio millón de registros por cámara y año. El archivo se ordena por carpetas, y en la base de datos solo está la ficha de cada cámara.
- **El despliegue para todos los servicios** (`docker compose down`). El FTP va en un proyecto de Compose aparte, como ya se hace con el frontal v2, para no perder imágenes en cada versión.
- **PostgreSQL está en el mismo servidor.** Si las imágenes llenan el disco, se cae PiarApp entero. El límite de espacio es imprescindible.
- **Ya existe un planificador de tareas**, que servirá para archivar, borrar y avisar.
- **La documentación actual dice que no se guardan imágenes** de las cámaras (`FUNCTIONAL_SPECS.md`). Habrá que corregirla al construir esto.

## Requisitos

**P1** es imprescindible, **P2** importante.

### Recepción

- **CAM-1** (P1). Un servidor FTP en el VPS recibe imágenes de varias cámaras a la vez, en modo pasivo.
- **CAM-2** (P1). Hay dos carpetas de subida, **1** y **2**, y la carpeta indica de qué cámara es la imagen. Cada cámara pertenece a un club y tiene usuario y contraseña propios, que solo sirven para su carpeta. Lo que se suba fuera de ella se rechaza.
- **CAM-3** (P1). Se acepta cualquier nombre de archivo, aunque se repita, y que la cámara cree subcarpetas dentro de la suya. Ninguna de las dos cosas hace fallar la subida.
- **CAM-4** (P1). Una subida cortada a medias nunca llega al archivo.
- **CAM-5** (P1). La recepción por FTP sigue funcionando mientras PiarApp se actualiza o está parado. Al volver, procesa lo pendiente. En la recogida por URL, esos minutos quedan como huecos.

### Recogida por URL

- **CAM-35** (P1). El administrador del club puede poner, cambiar y quitar la URL de recogida de cada cámara, y activar o parar la recogida, desde la versión 2 de PiarApp. Los socios no la ven ni la cambian. *Cambia con [`ORI`](webcams-origen-requisitos.md), aprobado el 2026-12-30: activar o parar pasa a ser elegir el origen de la cámara.*
- **CAM-36** (P1). Con la recogida activa, una tarea programada descarga una imagen por minuto de cada cámara. Lo recogido pasa por las mismas comprobaciones, archivo, limpieza y animaciones que lo recibido por FTP. *Cambia con [`ORI`](webcams-origen-requisitos.md), aprobado el 2026-12-30: cada cámara usa una sola vía, FTP o HTTP.*
- **CAM-37** (P1). Al configurar la URL se puede **probar**: PiarApp dice si obtiene una imagen válida o qué falla. La imagen no se enseña en la prueba, porque solo se obtiene por el endpoint de consulta.
- **CAM-38** (P1). Se admiten direcciones `http` y `https`, sin clave, con la clave en la propia URL o con autenticación básica o *digest*.
- **CAM-39** (P1). La URL se guarda cifrada, porque suele llevar la contraseña de la cámara. Una vez guardada, PiarApp solo enseña el nombre del servidor. No aparece completa en respuestas ni registros.
- **CAM-40** (P1). No se puede usar para acceder a direcciones internas del servidor ni de su red. Si se monta una VPN, su red se autoriza en la configuración del VPS, no desde PiarApp. No se siguen redirecciones.
- **CAM-41** (P1). Una cámara que no responde, tarda demasiado o envía algo que no es una imagen no retrasa a la otra ni afecta a PiarApp. Ese minuto queda como hueco y se intenta de nuevo al siguiente. El administrador ve el resultado del último intento.

### Archivo

- **CAM-6** (P1). Se guarda **una imagen por cámara y minuto**. Si llegan más, se conserva la primera y se descarta el resto.
- **CAM-7** (P1). La hora de la imagen es la de llegada al servidor, no la del reloj de la cámara. Se guarda en UTC y se enseña en la hora del club.
- **CAM-8** (P1). Las imágenes se ordenan en carpetas por cámara, año, mes y día.
- **CAM-9** (P1). La última imagen de una cámara se obtiene sin recorrer todo el archivo.
- **CAM-10** (P1). Una imagen está disponible en PiarApp menos de 60 segundos después de llegar.
- **CAM-11** (P1). Los minutos sin imagen quedan como huecos. No se rellenan con la anterior.

### Conservación

- **CAM-12** (P1). De cada cámara se conservan todas las imágenes del último día, una por hora de los 7 días siguientes y 5 al día hasta cumplir 365 días.
- **CAM-13** (P1). Una tarea diaria aligera cada tramo y borra lo que supera el año. Si un día no se ejecuta, la siguiente vez se pone al día. Nunca borra imágenes de las últimas 24 horas.
- **CAM-14** (P1). Hay un espacio máximo de 10 GB en el VPS para el conjunto de las cámaras. Al 80 % se avisa. Al llegar al máximo se borra lo más antiguo, y siempre queda espacio libre para PiarApp. Es una protección: en uso normal no se alcanza.
- **CAM-15** (P1). La imagen de cada hora es la primera de esa hora. Las 5 del día son las más próximas a las 9, 11, 13, 15 y 17 h del club, para que sean de día todo el año. Si falta alguna, vale la más cercana en la hora anterior o posterior; si tampoco la hay, queda el hueco.
- **CAM-16** (P1). Las imágenes no entran en la copia de seguridad de PiarApp. Si se pierde el disco, se pierde el histórico.

### Seguridad

- **CAM-17** (P1). El usuario de una cámara **solo puede subir archivos** a su carpeta. No puede descargar, listar, navegar, renombrar, sobrescribir ni borrar, tampoco lo que ha subido él mismo. No accede a otras cámaras ni al resto del servidor.
- **CAM-18** (P1). Solo se archivan imágenes JPEG, comprobadas por su contenido y no por su extensión, de 5 MB como máximo. Lo demás se elimina y se registra.
- **CAM-19** (P1). No hay acceso anónimo, y los intentos repetidos con contraseña errónea se bloquean. El bloqueo no debe dejar fuera a todo el ranchito porque falle una cámara: comparten dirección.
- ~~**CAM-20** (P1). FTPS en las cámaras que lo admitan.~~ Retirado el 2026-12-30: el protocolo es FTP. Lo sustituye CAM-34.
- **CAM-34** (P1). La subida es por **FTP sin cifrar**; no se ofrece FTPS. Las contraseñas son aleatorias y exclusivas de cada cámara.
- **CAM-21** (P1). El servidor FTP no tiene panel de administración ni acceso al histórico, a la base de datos o a la red interna de PiarApp.
- **CAM-22** (P1). Las contraseñas no están en el repositorio ni en el registro.
- **CAM-23** (P1). Las imágenes y las animaciones **solo se obtienen por el endpoint nuevo** de la API (CAM-30), con sesión y pertenencia activa al club. No hay direcciones públicas ni otra forma de descargarlas.
- **CAM-24** (P1). Las cámaras motorizadas trabajan con posición fija y sin seguimiento automático, para que el encuadre no cambie.

### Consulta

- **CAM-30** (P1). Un endpoint nuevo devuelve, para la cámara 1 o 2, una de estas cuatro cosas: la **imagen más reciente**, la **animación del último día**, la **del mes** o la **del año**.
- **CAM-31** (P1). La animación del día usa todas las imágenes de las últimas 24 horas. La del mes y la del año usan las 5 imágenes diarias (CAM-15) de los últimos 30 y 365 días, también en los días que aún conservan más, para que la velocidad no cambie. Los huecos se saltan.
- **CAM-32** (P1). Las animaciones están preparadas de antemano: pedirlas no obliga al servidor a crearlas. La del día tiene como mucho una hora de retraso; las del mes y el año se rehacen a diario.
- **CAM-33** (P1). Si aún no hay imágenes para lo que se pide, el endpoint lo dice con un mensaje claro. Si las hay de solo una parte del periodo, la animación se hace con ellas.

### Funcionamiento

- **CAM-25** (P1). La imagen más reciente se entrega con la hora a la que llegó, para que se vea si es antigua.
- ~~**CAM-26** (P2). Avisos a los administradores cuando una cámara se queda sin señal o vuelve.~~ Retirado el 2026-12-30: no se quieren esos avisos.
- **CAM-27** (P2). Un administrador da de alta, edita y desactiva cámaras, y cambia su contraseña, desde PiarApp. En la primera versión puede hacerse a mano en el servidor. *Cambia con [`ORI`](webcams-origen-requisitos.md), aprobado el 2026-12-30: asignar, renombrar y desactivar pasan a PiarApp; la contraseña del FTP sigue en el servidor.*
- **CAM-28** (P1). Sin cámaras configuradas, PiarApp funciona como hoy.
- **CAM-29** (P1). La descarga en la línea del ranchito se mantiene al mínimo: ver las cámaras en PiarApp no genera tráfico hacia ellas, y el servidor solo intercambia con ellas lo necesario para la subida o la recogida.

## Qué hace falta

**En las cámaras**
- Subida **programada** por FTP de una foto JPEG, no solo al detectar movimiento, con intervalo de 60 segundos.
- Modo pasivo.
- Carpeta de destino **1** o **2**, según la cámara.
- Corriente y conexión permanentes. Reolink, por ejemplo, permite intervalos desde 2 segundos, pero **sus modelos de batería no admiten la subida por intervalos**.

**En el ranchito**
- Router móvil con 4G. La tarifa no cobra la subida; de descarga conviene contar con 1 GB al mes.
- Actualizaciones automáticas de las cámaras y del router desactivadas o controladas: se descargan por la misma línea.

**En el VPS**
- 10 GB para las imágenes y las animaciones, dentro de los 20 GB libres.
- Puertos abiertos y nombre en el DNS.
- Poca memoria y procesador: son unas pocas imágenes por minuto. Lo que más procesador pide es crear las animaciones, una vez por hora.

## Se da por hecho cuando

- [ ] Cada cámara real sube durante 48 horas y se archiva al menos el 99 % de las imágenes que envía, con no más de una por minuto
- [ ] Se han medido la subida y la descarga del router durante la prueba, y la descarga mensual prevista es asumible
- [ ] Al desplegar PiarApp durante la prueba no se pierde ninguna imagen
- [ ] Una subida cortada, un archivo que no es imagen y uno demasiado grande no llegan al archivo
- [ ] Con la contraseña de una cámara no se puede descargar, listar ni borrar nada, ni subir a la carpeta de la otra
- [ ] Una imagen subida a la carpeta 1 sale como cámara 1, y la de la carpeta 2, como cámara 2
- [ ] Sin sesión, o con la de otro club, no se obtiene ninguna imagen ni animación
- [ ] El endpoint da la imagen más reciente y las tres animaciones, y se ven en un móvil Android y en un iPhone
- [ ] Crear las animaciones no ralentiza PiarApp en el VPS
- [ ] Un administrador configura una URL, la prueba y, en dos minutos, la imagen aparece como la más reciente de esa cámara
- [ ] Un socio no puede ver ni cambiar la URL, y la contraseña no aparece en respuestas ni registros, y en la copia de seguridad solo sale cifrada
- [ ] Las direcciones internas se rechazan, también si un nombre público apunta a una de ellas
- [ ] Con una cámara apagada o muy lenta, la otra se sigue recogiendo cada minuto
- [ ] Con un año de imágenes de ejemplo, el aligerado deja exactamente las de cada tramo, también con huecos y en los cambios de hora
- [ ] Pasarlo dos veces seguidas, o tras varios días parado, da el mismo resultado
- [ ] Al llegar al espacio máximo se borra lo más antiguo y PiarApp sigue funcionando
- [ ] Al desconectar la cámara se sigue viendo la última imagen con su hora, y se actualiza sola al volver

## Riesgos

| Riesgo | Qué se hace |
|---|---|
| La cámara no sube por intervalos, o lo hace de forma irregular | Probar las dos durante 48 horas antes de darlas por buenas. Si una no puede, habrá que cambiar esa cámara |
| El disco real es mayor de lo calculado | Medir durante la prueba. Bajar la calidad o la resolución en la cámara, que además ahorra datos móviles. El límite de espacio (CAM-14) protege PiarApp mientras tanto |
| El operador apaga el 3G | Confirmar que el router admite 4G antes de empezar |
| Cortes de internet en el ranchito | Quedan huecos. No se cuenta con que la cámara reenvíe lo perdido |
| Fallos de seguridad en el servidor FTP, que es código nuestro | Solo admite subidas. Contenedor aislado y sin privilegios, pruebas automáticas, versiones fijadas y actualizaciones periódicas |
| Alguien lee la contraseña, que viaja sin cifrar | Solo permite subir a una carpeta. Se cambia la contraseña y se borran las imágenes falsas |
| Las animaciones cargan demasiado el VPS | Se crean de una en una y con prioridad baja. Si no basta, se hace la del día con menos imágenes |
| El VPS no puede llegar a las cámaras por la red móvil | El FTP es la vía principal. Para la recogida, pedir IP pública al operador o montar una VPN |
| La URL se usa para atacar servicios internos | Solo la cambian los administradores, y las direcciones internas se rechazan (CAM-40) |

## Fuera de alcance

- Recoger imágenes de vídeo `rtsp://`, y montar la VPN del ranchito.
- Elegir otro intervalo: las dos vías trabajan con una imagen por minuto.
- La pantalla de configuración en el frontal clásico.
- Vídeo grabado por las cámaras, sonido, detección de movimiento y uso como sistema de seguridad.
- Avisos de cámara sin señal.
- Consultar una imagen de una fecha u hora concreta.
- Copia de seguridad de las imágenes y archivo fuera del VPS.

## Decisiones tomadas (2026-12-30)

| N.º | Decisión |
|---|---|
| D-1 | Son 2 cámaras, una Reolink E540 y una Ctronics MCTIPC-710C (aplicación O-KAM), conectadas por un router local con 3G |
| D-4 | El VPS tiene 20 GB libres y no se va a ampliar |
| D-8, en parte | La línea del ranchito no tiene coste extra por subida, pero sí por descarga |
| D-5 | Las cámaras solo las ven los socios activos del club |
| D-7 | Un día completo, 7 días con una imagen por hora y 5 al día hasta el año. Sustituye a D-3, que guardaba todos los minutos y no cabía con D-4 |
| D-9 | Las 5 imágenes diarias son las de las 9, 11, 13, 15 y 17 h del club |
| D-6 | El servidor FTP es propio, en Python, y solo permite subir archivos |
| D-11 | El protocolo es FTP, no FTPS |
| D-12 | Se sube a la carpeta 1 o 2, que indica la cámara |
| D-13 | No hay riesgo de datos personales, así que no se trata en este documento. Sustituye a D-2 |
| D-14 | Las imágenes solo se obtienen por un endpoint nuevo: la más reciente, o animación del último día, del mes o del año |
| D-15 | Sin avisos de cámara sin señal |
| D-16 | La recogida programada desde el VPS entra en el alcance, con una URL que configura el usuario. Se entiende que es el administrador del club |
| D-10 | Se da por hecho que la Ctronics puede subir fotos programadas por FTP, sin haberlo podido mirar |

## Decisiones pendientes

| N.º | Pregunta | Propuesta |
|---|---|---|
| D-8 | ¿Qué operador tiene el router, cuánta descarga incluye la tarifa y admite 4G? | Comprobarlo antes de la prueba |
| D-17 | ¿Cómo llegará el VPS a las cámaras para la recogida? | Preguntar al operador si da IP pública. Si no, VPN. No impide construir el resto |

## Por comprobar en la prueba

- Que las dos cámaras suben una foto cada 60 segundos, sin depender del movimiento.
- Que aceptan un servidor que no deja listar ni borrar. Algunas hacen una prueba previa que podría exigirlo.
- Que el servidor ve la dirección real de la cámara detrás de Docker, necesaria para bloquear intentos de acceso.
- Que alguna de las cámaras da una foto por URL, y que el VPS llega a ella.
- El tamaño real de las imágenes y los datos móviles que gastan.

## Fuentes

- pyftpdlib: [documentación](https://pyftpdlib.readthedocs.io/) y [repositorio](https://github.com/giampaolo/pyftpdlib)
- Reolink: [configurar FTP](https://support.reolink.com/hc/en-us/articles/360020081034-How-to-Set-up-FTP-for-Reolink-Products/)
- Apagado del 3G: [guía de Vodafone](https://www.vodafone.es/c/empresas/es/asesoramiento-digitalizacion-empresas-vhub/centro-de-conocimiento/fin-del-3g-espana/) y [fechas por operador](https://evaluamovil.es/apagon-2g-3g-espana/), un comparador que conviene contrastar con el operador
- Reolink E540: [ficha oficial](https://reolink.com/product/e-series-e540/) y [modelos con subida por FTP](https://timelapserobot.com/en/resources/reolink-timelapse), de un tercero
- Ctronics: [manual de una 710C](https://manuals.plus/ae/1005006588548877), [manual de la serie CTIPC](https://manuals.plus/ctronics/ctipc-series-ip-camera-manual), leídos solo en extracto, y [guía de FTP de otro modelo](https://www.cameraftp.com/CameraFTP/Support/Ctronics_CloudRecording.aspx)
