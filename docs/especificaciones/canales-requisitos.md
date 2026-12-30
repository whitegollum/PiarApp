# Canales de vuelo: requisitos

> **Fecha:** 2026-12-30 · **Estado:** aprobado el 2026-12-30 · **Prefijo:** `CNL` · **Siguiente paso:** construir según el [diseño técnico](canales-diseno-tecnico.md)

Tiene dos partes. La **A** pone por escrito la reserva de canales que ya existe y que hay que conservar. La **B** es lo nuevo: avisar de las interferencias entre emisores analógicos y digitales en canales vecinos.

## Qué se quiere

Los pilotos se reparten ocho canales de vídeo para no quitarse la imagen unos a otros. Hoy PiarApp solo avisa cuando dos coinciden en el **mismo** canal.

No basta: un emisor digital interfiere en uno analógico **aunque estén en canales distintos**, si son vecinos. Quien vuela en analógico puede perder la imagen, y con ella el avión, estando en un canal que PiarApp le da por libre.

Se quiere que, cuando un piloto está en un canal, los canales vecinos aparezcan **ocupados por interferencias**, con el nombre de ese piloto, a quienes usan la otra tecnología. Entre dos digitales, o entre dos analógicos, no cambia nada.

## Palabras

- **Canal:** uno de los ocho de PiarApp, numerados por frecuencia como los de RaceBand (R1 a R8). Cada sistema de gafas les da su nombre: el canal 6 es R6 en RaceBand y CH8 en DJI Vista.
- **Tecnología:** analógica o digital.
- **Canal vecino:** el anterior y el siguiente **por número de canal de PiarApp**, no por el nombre que muestran las gafas. Los del 4 son el 3 y el 5; el 1 y el 8 solo tienen uno.
- **Estar en un canal:** haber entrado en él, en tierra o en vuelo.

## Situación actual

Comprobado en el código el 2026-12-30:

- **La reserva funciona como cuenta la parte A**, para socios y para invitados con QR, en los dos frontales. Casi no tiene pruebas: solo los permisos de las rutas y parte de la lógica de la versión 2.
- **El servidor no sabe con qué sistema vuela nadie.** Las gafas elegidas se guardan solo en el dispositivo y sirven para poner nombre y frecuencia a cada canal.
- **Una de las opciones de gafas mezcla las dos tecnologías:** «Analógico / HDZero / DJI O4 (Race)». Con ella no se puede saber si alguien es analógico. Las otras cuatro (DJI Vista, DJI O3, DJI O4 y Walksnail) son digitales.
- **Dos despegues a la vez** en el mismo canal no están protegidos en la base de datos (`DAT-8`). Hoy no llega a fallar porque el servidor los atiende de uno en uno; fallaría con más de un proceso.
- **Lo reservado por socios se vacía a diario a las 4:00.** Un invitado conserva su canal hasta la limpieza de las 4:30, y solo si lleva más de 24 horas sin actividad.
- **Esas horas son las del servidor, no las de Madrid.** Las tareas no reciben la zona, aunque el planificador sí la tenga. Con el servidor en UTC, las 4:00 son las 5:00 en invierno y las 6:00 en verano. Es un fallo y se arregla aparte.
- `FUNCTIONAL_SPECS.md` no habla de los canales.

## Comportamiento esperado

Los ejemplos usan a Ana, digital, y a Luis, analógico.

1. **Dado** que Ana está en el canal 4, **cuando** Luis abre Canales, **entonces** ve el 3 y el 5 ocupados, con el texto «Interferencias con Ana (canal 4)». El 4 se ve ocupado por Ana, como hoy.
2. **Dado** que Luis está en el canal 4, **cuando** Ana abre Canales, **entonces** ve el 3 y el 5 ocupados por interferencias con Luis. El aviso va en los dos sentidos.
3. **Dado** que Ana está en el canal 4, **cuando** otro piloto digital abre Canales, **entonces** ve el 3 y el 5 libres. Lo mismo entre dos analógicos.
4. **Dado** que Ana **vuela** en el 4 y Luis está en el 5, **cuando** Luis intenta despegar, **entonces** no puede, y se le dice que Ana está volando en el canal 4 y le interfiere.
5. **Dado** que Ana está en el 4 **en tierra** y Luis en el 5, **cuando** Luis despega, **entonces** puede, y es Ana quien no podrá despegar hasta que Luis aterrice.
6. **Dado** que Ana sale del 4, **entonces** los canales 3 y 5 vuelven a verse libres para Luis en la siguiente actualización.
7. **Dado** un canal con interferencias por los dos lados, **entonces** se nombra a todos los pilotos que las causan.
8. **Dado** un piloto que usaba la opción de gafas mezclada, **cuando** abre Canales por primera vez, **entonces** se le pide que elija entre Analógico, DJI O4 (Race) y HDZero antes de entrar en un canal.

## Requisitos

**P1** es imprescindible, **P2** importante.

### Parte A. Lo que ya hace y se conserva

- **CNL-1** (P1). Cada club tiene ocho canales propios. Lo que pasa en uno no afecta a otro club.
- **CNL-2** (P1). Los socios activos del club ven y usan los canales con su cuenta. Los invitados, con el pase del QR, que solo vale para ese club.
- **CNL-3** (P1). El panel enseña quién está en cada canal, si es invitado y si está en vuelo.
- **CNL-4** (P1). Cada piloto está como mucho en un canal del club.
- **CNL-5** (P1). Varios pilotos pueden estar en el mismo canal, para volar por turnos.
- **CNL-6** (P1). No se puede despegar si otro piloto vuela en el mismo canal. Aterrizar se puede siempre.
- **CNL-7** (P1). O4-5 y O4-6, de DJI O4, son dos frecuencias del canal 5 que se usan a la vez sin estorbarse. Quien está en el canal 5 con otro sistema ocupa las dos.
- **CNL-8** (P1). Cada canal se muestra con el nombre y la frecuencia de las gafas elegidas. Los que esas gafas no tienen se ven como no disponibles.
- **CNL-9** (P1). El panel se actualiza solo cada 5 segundos. En la versión 2, si se pierde la conexión, avisa de que puede no estar al día.
- **CNL-10** (P1). Los canales de los socios se vacían a diario a las 4:00, y los pases de invitado con más de 24 horas sin actividad se borran.

### Parte B. Tecnología de cada piloto

- **CNL-11** (P1). La opción «Analógico / HDZero / DJI O4 (Race)» se divide en tres: **Analógico**, **DJI O4 (Race)** y **HDZero**. Las dos últimas son digitales. Las tres conservan los nombres R1 a R8 y sus frecuencias.
- **CNL-12** (P1). Quien tenía guardada la opción mezclada elige una de las tres antes de volver a entrar en un canal. PiarApp no lo supone.
- **CNL-13** (P1). Al entrar en un canal, el servidor guarda si el piloto es analógico o digital, tanto de socios como de invitados.
- **CNL-14** (P1). Si un piloto cambia de tecnología estando en un canal, los demás ven el cambio en la siguiente actualización. En vuelo no se puede cambiar.
- **CNL-15** (P2). El panel dice junto a cada piloto si es analógico o digital.

### Parte B. Interferencias

- **CNL-16** (P1). Dos pilotos del mismo club se interfieren si uno es analógico y el otro digital y están en canales vecinos. Da igual cuál sea cada uno.
- **CNL-17** (P1). Dos digitales, o dos analógicos, en canales vecinos no se interfieren.
- **CNL-18** (P1). Un canal con interferencias se ve ocupado, no libre, y dice con quién y en qué canal está. Se distingue de un canal con alguien dentro por icono y texto, no solo por color (`UX-8`).
- **CNL-19** (P1). La interferencia cuenta desde que el otro piloto **entra** en su canal, aunque no esté volando.
- **CNL-20** (P1). En un canal con interferencias se puede entrar, como en uno compartido, pero no despegar mientras vuele quien las causa. Aterrizar se puede siempre.
- **CNL-21** (P1). Quien ya está en un canal ve el aviso si después entra en uno vecino alguien de la otra tecnología.
- **CNL-22** (P1). El servidor decide si se puede despegar, con la misma regla para socios e invitados. Al rechazarlo dice quién lo impide y en qué canal está.
- **CNL-23** (P1). Si dos pilotos que se interfieren despegan a la vez, solo uno lo consigue. Vale también para dos en el mismo canal.
- **CNL-24** (P1). O4-5 y O4-6 cuentan como canal 5: sus vecinos son el 4 y el 6.
- **CNL-25** (P1). El nombre del canal vecino se da con el de las gafas de quien mira. Si no lo tienen, se dice el número de canal.

### Parte B. Pantallas y convivencia

- **CNL-26** (P1). Funciona igual en la versión 2 y en el frontal clásico, para socios y para invitados.
- **CNL-27** (P1). En Inicio de la versión 2, los canales con interferencias no se cuentan como libres, y el aviso de «No vueles» aparece también cuando quien vuela está en un canal vecino que interfiere.
- **CNL-28** (P1). Si no se conoce la tecnología de un piloto, porque entró con una versión anterior de la aplicación, los canales vecinos avisan a todos de una **posible** interferencia, sin impedir el despegue.
- **CNL-29** (P1). No se guarda ningún dato personal nuevo. La tecnología se borra al salir del canal o al vaciarse los canales.

## Se da por hecho cuando

- [ ] Con un digital en el canal 4, un analógico ve el 3 y el 5 ocupados con su nombre, y el 2 y el 6 libres. Al revés, lo mismo
- [ ] Con un digital en el 4, otro digital ve libres el 3 y el 5. Con dos analógicos, igual
- [ ] Con alguien en el 1 o en el 8, solo se marca un vecino
- [ ] Un piloto con DJI Vista en CH8 (canal 6) marca para un analógico el R5 y el R7
- [ ] La API rechaza el despegue con el vecino de la otra tecnología en vuelo, y lo permite si está en tierra, en las cuatro combinaciones de socio e invitado
- [ ] En PostgreSQL, dos despegues simultáneos que se interfieren dejan a un solo piloto en vuelo
- [ ] Un piloto en un club no marca nada en otro
- [ ] Un móvil con la opción antigua guardada pide elegir, en los dos frontales
- [ ] Una reserva sin tecnología avisa sin bloquear
- [ ] La parte A tiene pruebas que citan `CNL-1` a `CNL-10`
- [ ] Probado en el campo por un piloto analógico y uno digital
- [ ] `FUNCTIONAL_SPECS.md` cuenta los canales

## Riesgos

| Riesgo | Qué se hace |
|---|---|
| Un piloto elige mal la tecnología y nadie recibe el aviso | Una opción por sistema, con nombres claros, sin valor supuesto (CNL-12), y la tecnología a la vista de los demás (CNL-15) |
| Alguien se va del campo sin salir de su canal y deja marcados tres en vez de uno | En tierra solo avisa, no impide volar (CNL-20) |
| Con analógicos y digitales mezclados quedan pocos canales libres | Es el efecto buscado. Se puede entrar igualmente y volar por turnos |
| Alguien se fía de que no hay aviso | El aviso solo conoce a quien ha entrado en un canal. Se mantiene el texto que pide entrar antes de despegar |
| Un digital potente interfiere a más de un canal de distancia | Fuera de alcance. Se valora tras la prueba en el campo |

## Fuera de alcance

- Calcular interferencias por potencia, distancia, antena o ancho de banda.
- Interferencias entre dos digitales o dos analógicos en canales vecinos.
- Proponer el mejor canal o reservar para otro día.
- Avisos al móvil con la aplicación cerrada.

## Decisiones tomadas

| N.º | Decisión | Fecha |
|---|---|---|
| D-1 | La opción de gafas mezclada se divide en tres: Analógico, DJI O4 (Race) y HDZero | 2026-12-30 |
| D-2 | Los vecinos de un canal son el anterior y el siguiente: los del 4 son el 3 y el 5 | 2026-12-30 |
| D-3 | En un canal con interferencias se puede entrar, pero no despegar mientras vuele el otro | 2026-12-30 |
| D-4 | HDZero cuenta como digital para las interferencias | 2026-12-30 |
| D-5 | Se cambian los dos frontales | 2026-12-30 |
