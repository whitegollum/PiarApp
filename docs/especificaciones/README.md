# Cómo trabajamos con especificaciones

En PiarApp se acuerda por escrito **qué** se quiere y **cómo** se hará antes de programarlo (SDD, *spec-driven development*). La especificación manda: si el código y ella no coinciden, uno de los dos está mal y se corrige.

## Qué documento manda

1. [CONSTITUTION.md](../../CONSTITUTION.md): las reglas de todo el proyecto.
2. Los **requisitos** de cada función: qué se quiere y cómo se sabrá que está hecho.
3. Su **diseño técnico**: cómo se construye y en qué orden.
4. El código y sus pruebas.

Si dos se contradicen, vale el de arriba. Las excepciones que PiarApp tiene hoy a la constitución están en [PLAN_CONSTITUCION.md](../PLAN_CONSTITUCION.md#excepciones-aceptadas).

## Cuándo hace falta

| Cambio | Qué se escribe |
|---|---|
| Función nueva, o cambia lo que ve o puede hacer el usuario | Requisitos y diseño |
| Toca permisos, datos personales, la base de datos o un contrato con otra aplicación | Requisitos y diseño, aunque el cambio sea pequeño |
| Función pequeña, que cabe en un PR y no toca nada de lo anterior | Solo requisitos, con un párrafo de diseño al final |
| Arreglo: el código no hace lo que ya estaba acordado | Nada. Una prueba que falla sin el arreglo (`CAL-4`) |
| Textos, estilos, dependencias u orden interno sin cambios visibles | Nada |

En caso de duda, se empieza por los requisitos: es lo más barato de cambiar.

## Los pasos

| Paso | Resultado | Para seguir hace falta |
|---|---|---|
| 1. **Requisitos** | `<función>-requisitos.md` | Aprobación de la persona responsable, sin preguntas que cambien el alcance |
| 2. **Diseño** | `<función>-diseno-tecnico.md`, contrastado con el código actual y con la constitución | Aprobación. Cada requisito P1 tiene un paso de construcción que lo cubre |
| 3. **Construcción** | Una rama y un PR por cada paso del diseño, con sus pruebas | CI en verde |
| 4. **Cierre** | Lista «Se da por hecho cuando» comprobada, documentación al día e índice actualizado | — |

- **No se programa nada de un paso sin aprobar.** Un prototipo para resolver una duda sí vale, pero no entra en el repositorio, y el diseño cuenta qué se probó.
- **Si al construir algo no encaja, se para y se corrige primero el documento.** Si cambia un requisito, se vuelve a aprobar.
- **Lo que no se sabe se escribe** como decisión pendiente o como suposición. No se inventa.

## Los archivos

Todo va en esta carpeta, con el mismo nombre de función delante. Se parte de las plantillas:

- [plantilla-requisitos.md](plantilla-requisitos.md)
- [plantilla-diseno-tecnico.md](plantilla-diseno-tecnico.md)

Las tareas no tienen archivo propio: son la tabla «Orden de construcción» del diseño. Una petición de otro proyecto se guarda tal como llega y hace de requisitos si tiene requisitos numerados y criterios para darla por hecha.

**Estados:** `borrador` → `aprobado` → `en construcción` → `hecho`, o `descartado`. Cada documento lleva el suyo en la cabecera, con su fecha.

## Identificadores

- Cada función tiene un prefijo propio de tres o cuatro letras: `CAM-6`, `SSO-4`. No puede coincidir con otro del índice ni con los de la constitución (`SEG`, `API`, `DAT`…).
- Un número no se reutiliza ni cambia de significado. Si un requisito se retira, se deja tachado con el motivo.
- Se citan en el diseño, en el PR y en las pruebas. Una línea basta: `"""CAM-6: solo se guarda una imagen por minuto."""`. Así, `git grep CAM-6` lleva del requisito a su prueba.

## Lo que ya existía

[FUNCTIONAL_SPECS.md](../FUNCTIONAL_SPECS.md) mezcla lo construido con ideas que nunca se hicieron. **No sirve para saber qué hace PiarApp hoy:** eso lo dicen el código y sus pruebas.

No se va a reescribir de golpe. Cuando una función nueva toque un área:

1. Se comprueba en el código qué hace hoy, y los requisitos lo cuentan en «Situación actual».
2. Al cerrar, se corrige esa sección de `FUNCTIONAL_SPECS.md`: se queda lo que es cierto y se borra lo demás.

## Índice

| Función | Prefijo | Documentos | Estado |
|---|---|---|---|
| Webcams del ranchito | `CAM` | [Requisitos](webcams-requisitos.md) · [Diseño](webcams-diseno-tecnico.md) | **En construcción**, aprobado el 2026-12-30. Pasos 1, 3, 4 y 5 de 5 integrados: servidor FTP, archivo, animaciones con su endpoint, y recogida por URL. Falta el paso 2, la prueba de 48 horas. Faltan los datos del router |
| Pantalla de las webcams | `VIS` | [Requisitos](webcams-pantalla-requisitos.md) · [Diseño](webcams-pantalla-diseno-tecnico.md) | **En construcción**, aprobado el 2026-12-30. Pasos 1 y 2 de 3 integrados: consulta para socios y pantalla. El 3, la tarjeta en Inicio, está construido y sin integrar. Falta probarlo en un iPhone y un Android, y medir las fotos y los vídeos reales |
| Origen de cada webcam | `ORI` | [Requisitos](webcams-origen-requisitos.md) · [Diseño](webcams-origen-diseno-tecnico.md) | **En construcción**, aprobado el 2026-12-30. Los 2 pasos están integrados: un solo origen por cámara, y la pantalla con la ayuda del FTP. Falta comprobarlo con las cámaras reales |
| Entrar en Robots con la cuenta de PiarApp | `SSO` | [Petición y contrato](peticion-piarapp.md) | Integrado en `main` ([PR 9](https://github.com/whitegollum/PiarApp/pull/9)). Falta repasar «Se da por hecho cuando» |
| Arranque seguro | `ARR` | [Requisitos, con el diseño](arranque-seguro-requisitos.md) | **En construcción**, aprobado el 2026-12-30. Falta desplegar |
| Canales de vuelo, con interferencias entre analógicos y digitales | `CNL` | [Requisitos](canales-requisitos.md) · [Diseño](canales-diseno-tecnico.md) | **En construcción**, aprobado el 2026-12-30. Pasos 1 a 3 de 4 integrados: pruebas de lo que ya hacía el servidor, las interferencias en el servidor, y la versión 2. El 4, el frontal clásico, está construido y sin integrar. Falta probarlo en el campo con un piloto analógico y uno digital |
