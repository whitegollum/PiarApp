# Arranque seguro: requisitos

> **Fecha:** 2026-12-30 · **Estado:** en construcción, aprobado el 2026-12-30 · **Prefijo:** `ARR` · **Siguiente paso:** desplegar

## Qué se quiere

Que PiarApp no pueda funcionar en producción con una clave de sesión que cualquiera conoce.

`SECRET_KEY` firma las sesiones. Quien la conoce puede fabricarse la sesión de cualquier persona, también la de un superadministrador, sin saber su contraseña. El repositorio es público, y con él todas las claves de ejemplo.

Es el bloque 3.1 del [plan](../PLAN_CONSTITUCION.md) y cumple `SEG-3` y parte de `CFG-2`.

## Situación actual

Comprobado en el código y en el historial el 2026-12-30:

- Si falta `SECRET_KEY`, la API arranca igualmente con `tu-clave-secreta-aqui`, escrita en `config.py`. Si está vacía, usa la clave vacía. No avisa en ningún caso.
- Hay **seis claves publicadas**, contando el historial: la de `config.py`, la de `.env.example`, la de `TECHNICAL_REQUIREMENTS.md`, las dos de las pruebas y la pila local, y `change_this_in_production_secret_key`, que estuvo escrita en el `docker-compose.yml` de producción. Cuatro tienen más de 32 caracteres: medir la longitud no basta para detectarlas.
- La clave solo firma las sesiones. Cambiarla no afecta a contraseñas, invitaciones, invitados, acceso a Robots ni cámaras.
- `.env.example` repite `CORS_ORIGINS` y `TWO_FACTOR_ENABLED`.
- La clave que usa producción se comprobó el 2026-12-30 y es correcta.

## Comportamiento esperado

1. **Dado** un servidor con PostgreSQL y una clave propia, **cuando** arranca, **entonces** todo funciona como hoy y nadie pierde la sesión.
2. **Dado** un servidor con PostgreSQL y una clave vacía, publicada o corta, **cuando** arranca, **entonces** se detiene antes de tocar la base de datos, y el registro dice qué falla y cómo generar una clave.
3. **Dado** un equipo de desarrollo con SQLite y la clave de ejemplo, **cuando** arranca, **entonces** funciona y el registro lo avisa.
4. **Dado** que se cambia la clave, **cuando** alguien con la sesión abierta vuelve a PiarApp, **entonces** tiene que identificarse otra vez, y nada más cambia.

## Requisitos

**P1** es imprescindible, **P2** importante.

- **ARR-1** (P1). Con PostgreSQL, la API no arranca si `SECRET_KEY` falta, está vacía o solo tiene espacios.
- **ARR-2** (P1). Con PostgreSQL, tampoco arranca si la clave es una de las publicadas en el repositorio, también en su historial.
- **ARR-3** (P1). Con PostgreSQL, tampoco arranca si la clave tiene menos de 32 caracteres.
- **ARR-4** (P1). La comprobación es lo primero del arranque: si falla, no se aplican migraciones ni se programan tareas.
- **ARR-5** (P1). El mensaje dice qué variable falla, por qué y con qué orden se genera una clave. Nunca muestra la clave, ni entera ni en parte.
- **ARR-6** (P1). Con SQLite, la API arranca en los mismos casos y lo avisa en el registro.
- **ARR-7** (P1). Las pruebas, la integración continua, la pila local y los scripts de `backend/scripts/` siguen funcionando sin configurar nada nuevo.
- **ARR-8** (P1). Hay una forma documentada de comprobar la clave de producción **antes** de desplegar esta versión, sin mostrarla.
- **ARR-9** (P2). `.env.example` tiene cada variable una sola vez y deja `SECRET_KEY` vacía, con la orden para generarla. Se retira la clave de ejemplo de `TECHNICAL_REQUIREMENTS.md`.

## Se da por hecho cuando

- [x] Hay una prueba por cada caso de `ARR-1` a `ARR-3`, que falla sin el cambio, y otra con una clave propia que sí arranca
- [x] Una prueba comprueba que, al fallar, no se han ejecutado las migraciones y que la clave no sale en el registro
- [x] Una prueba comprueba que con SQLite arranca y avisa
- [ ] La integración continua pasa entera, también en PostgreSQL y con las imágenes de Docker
- [ ] La clave de producción se ha comprobado antes de desplegar, y la aplicación arranca con esta versión

## Riesgos

| Riesgo | Qué se hace |
|---|---|
| Producción usa hoy una clave publicada o corta: al desplegar, PiarApp no arrancaría y Docker la reiniciaría sin parar | Comprobarla antes (`ARR-8`). Si hace falta, cambiarla antes de desplegar |
| Cambiar la clave cierra todas las sesiones una vez | Avisar a los socios, o hacerlo a una hora tranquila |
| Alguien usa SQLite en producción y solo recibe un aviso | La producción documentada es PostgreSQL. El aviso queda en el registro |

**Si la clave de producción resulta ser una publicada,** hay que cambiarla ese mismo día, sin esperar a esta versión: el fallo existiría ya hoy.

## Fuera de alcance

- Cambiar la clave de forma periódica, o admitir dos a la vez para no cerrar sesiones.
- Comprobar otras variables, como la contraseña de PostgreSQL.
- La contraseña SMTP (bloque 3.5) y la sesión en `localStorage` (excepción de `SEG-6`).

## Decisiones tomadas

| N.º | Decisión | Fecha |
|---|---|---|
| D-1 | Producción se distingue por la base de datos: PostgreSQL exige clave propia y SQLite solo avisa. Una variable `ENTORNO` se puede olvidar, y entonces no protegería | 2026-12-30 |
| D-2 | Se rechazan las claves de menos de 32 caracteres. Las cortas se pueden adivinar a partir de una sesión | 2026-12-30 |

## Diseño

Cabe en un PR y no toca la base de datos, los permisos ni la API, así que no lleva documento aparte.

- **Regla:** una función en `backend/app/utils/security.py` recibe la clave y devuelve el motivo del rechazo, o nada. No lee la configuración, y así se prueba sola. La lista de claves publicadas está junto a ella.
- **Arranque:** `lifespan`, en `main.py`, la llama antes de `run_migrations()`. Con PostgreSQL lanza un error que impide arrancar; con SQLite registra un aviso. No se comprueba al importar la configuración, porque eso rompería los scripts y la comprobación de las imágenes en la integración continua.
- **Valor por defecto:** `secret_key` pasa a estar vacía en `config.py`. Con SQLite y sin clave, se genera una al azar en cada arranque: funciona, pero las sesiones se cierran al reiniciar, y el aviso lo dice.
- **Comprobar producción** (`ARR-8`): la orden está en [DEPLOYMENT.md](../DEPLOYMENT.md) y no muestra la clave. Para una versión anterior a esta, que no tiene la función, se hizo a mano.
- **Pruebas:** usan una clave al azar. La anterior era corta y estaba publicada, y en la integración continua se arranca sobre PostgreSQL.
- **Para volver atrás:** desplegar la versión anterior. No hay datos que deshacer.
