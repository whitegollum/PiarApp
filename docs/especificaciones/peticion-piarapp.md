# Petición a PiarApp: entrar en Robots con la cuenta de PiarApp

> **Para:** el proyecto PiarApp · **De:** Robots Cerdos Voladores · **Fecha:** 2026-12-29 · **Versión del contrato:** 1

Este documento se entiende solo: no hace falta conocer el proyecto Robots. Las reglas citadas (`SEG-7`, `API-4`…) son las de la constitución de PiarApp.

## Qué se pide y por qué

Robots es la web de torneos de combates de robots de los clubes, en `https://robots.cerdosvoladores.org`. Cada club de PiarApp tiene allí su zona: `/clubes/1`, `/clubes/2`… Quien administra el club en PiarApp dirige sus torneos.

Robots no tendrá cuentas ni contraseñas propias. Necesita que PiarApp le diga **quién es** la persona y **qué rol tiene en cada club**. Hoy no hay forma de hacerlo: la sesión de PiarApp vive en el navegador, dentro de `app2.cerdosvoladores.org`, y otra web no puede leerla.

Se pide el flujo habitual de código de autorización con PKCE (los nombres son los de OAuth 2.0), para **un único cliente**. No hace falta un servidor OAuth completo ni una librería nueva.

```
Navegador            Robots (servidor)        PiarApp (web v2)       PiarApp (API)
   │ Entrar ────────────►│                         │                      │
   │◄── redirige ────────│                         │                      │
   │ /autorizar ──────────────────────────────────►│ se identifica        │
   │                     │                         │ «Continuar» ────────►│
   │                     │                         │◄── destino con código│
   │◄── vuelve a Robots con el código ─────────────│                      │
   │────────────────────►│ canjea el código (servidor a servidor) ───────►│
   │                     │◄───────────── identidad y roles ───────────────│
   │◄── sesión de Robots─│                         │                      │
```

La contraseña y los *tokens* de PiarApp no salen nunca de PiarApp.

## Comportamiento esperado

1. **Dado** que no tengo sesión en PiarApp, **cuando** Robots me envía a `/autorizar`, **entonces** veo la entrada de siempre y, al identificarme, llego a la confirmación, no al inicio.
2. **Dado** que entro con Google, **cuando** vuelvo de Google, **entonces** también llego a la confirmación.
3. **Dado** que tengo sesión, **cuando** llego a `/autorizar`, **entonces** veo «Entrar en Robots Cerdos Voladores» con «Continuar como *nombre*», «Usar otra cuenta» y «Cancelar».
4. **Dado** que pulso «Continuar», **entonces** vuelvo a Robots identificado.
5. **Dado** que pulso «Cancelar», **entonces** vuelvo a Robots sin entrar.
6. **Dado** que pulso «Usar otra cuenta», **entonces** se cierra mi sesión de PiarApp y, tras entrar con la otra, llego a la confirmación.
7. **Dado** un enlace manipulado, con otro cliente u otra dirección de vuelta, **entonces** veo un error y no salgo de PiarApp.

## Requisitos

- **SSO-1.** La pantalla `/autorizar` existe en el frontal v2. El clásico no cambia.
- **SSO-2.** Después de cualquier forma de entrar (contraseña, Google, registro o invitación) se vuelve a la autorización pendiente, si la hay. Hoy la entrada termina siempre en el inicio.
- **SSO-3.** La dirección de vuelta se compara completa con la configurada. Si no coincide, no se redirige, tampoco al cancelar.
- **SSO-4.** El código se genera con `secrets.token_urlsafe(32)`, dura 60 segundos, sirve una vez y se guarda solo como *hash* (`SEG-7`), junto con la persona, la dirección de vuelta y el `code_challenge`.
- **SSO-5.** El código se consume de forma atómica: de dos canjes simultáneos, solo uno sale bien. Un intento con verificador erróneo también lo gasta.
- **SSO-6.** Solo se admite `S256`.
- **SSO-7.** Todos los fallos de canje responden igual, sin decir cuál fue.
- **SSO-8.** Se puede autorizar a cualquier persona activa, aunque no pertenezca a ningún club. Robots decide qué le deja hacer.
- **SSO-9.** Solo se informa de pertenencias con `estado = activo` (`ORG-6`).
- **SSO-10.** No se devuelven correos, teléfonos, *tokens* ni ningún otro dato de la persona.
- **SSO-11.** El secreto del cliente se compara en tiempo constante. Ni él ni los códigos aparecen en el registro (`CFG-6`).
- **SSO-12.** Sin configurar, PiarApp funciona exactamente como hoy (`CFG-4`).
- **SSO-13.** Los códigos caducados se eliminan.

## Contrato

### Pantalla `GET https://app2.cerdosvoladores.org/autorizar`

| Parámetro | Valor |
|---|---|
| `response_type` | `code` |
| `client_id` | `robots` |
| `redirect_uri` | `https://robots.cerdosvoladores.org/api/auth/vuelta` |
| `state` | Texto aleatorio de Robots. Se devuelve sin tocar |
| `code_challenge` | SHA-256 del verificador, en base64url sin relleno |
| `code_challenge_method` | `S256` |

Vuelta correcta: `{redirect_uri}?code=…&state=…`. Al cancelar: `{redirect_uri}?error=access_denied&state=…`.

### `GET /api/sso/cliente?client_id=…&redirect_uri=…` · público

Lo usa la pantalla para validar la petición antes de enseñar nada.

- `200` → `{ "nombre": "Robots Cerdos Voladores" }`
- `400` si no coincide con lo configurado.

### `POST /api/sso/autorizar` · con la sesión de PiarApp (`get_current_user`)

```json
{ "client_id": "robots", "redirect_uri": "https://robots.cerdosvoladores.org/api/auth/vuelta",
  "state": "…", "code_challenge": "…", "code_challenge_method": "S256" }
```

- `200` → `{ "destino": "https://robots.cerdosvoladores.org/api/auth/vuelta?code=…&state=…" }`
- `400` si el cliente, la dirección o el método no son válidos. `401` sin sesión.

### `POST /api/sso/token` · HTTP Basic (`robots` y el secreto)

```json
{ "grant_type": "authorization_code", "code": "…",
  "redirect_uri": "https://robots.cerdosvoladores.org/api/auth/vuelta", "code_verifier": "…" }
```

- `200` → una **identidad**:

```json
{
  "usuario_id": 12,
  "activo": true,
  "nombre": "Ana García",
  "es_superadmin": false,
  "clubes": [ { "club_id": 1, "rol": "administrador" }, { "club_id": 4, "rol": "socio" } ]
}
```

- `400` si el canje falla. `401` si las credenciales no son válidas.
- `clubes` son las pertenencias activas de la persona, y puede venir vacía. Un superadministrador se distingue por `es_superadmin`; no hace falta enumerarle todos los clubes.

### `GET /api/sso/usuarios/{usuario_id}` · HTTP Basic

Robots lo consulta cada 15 minutos de uso para aplicar los cambios de rol y las bajas.

- `200` → la misma identidad, actualizada.
- Si la persona no existe o está desactivada: `200` → `{ "usuario_id": 12, "activo": false }`.

Se responde `200` y no `404` a propósito. Un `404` también aparece si se despliega una versión sin esta función, y Robots cerraría la sesión de todo el mundo en pleno torneo.

### `GET /api/sso/clubes` · HTTP Basic

Robots necesita el nombre de cada club para su zona pública, que se ve sin sesión.

- `200` → todos los clubes:

```json
[ { "club_id": 1, "nombre": "Cerdos Voladores", "logo_url": "https://app2.cerdosvoladores.org/uploads/images/….webp" } ]
```

- `logo_url` es una dirección completa si el logo está subido a PiarApp, y `null` en otro caso.
- **No se filtra por `Club.estado`:** los clubes se crean como `inactivo` y ninguna ruta usa ese campo para dar acceso. Filtrar dejaría fuera clubes en uso.
- El listado está limitado (`API-9`) a 500 clubes.

## Configuración

| Variable | Contenido |
|---|---|
| `SSO_ROBOTS_CLIENT_SECRET` | Al menos 32 bytes aleatorios. Se acuerda fuera del repositorio |
| `SSO_ROBOTS_REDIRECT_URI` | `https://robots.cerdosvoladores.org/api/auth/vuelta`; en local, la de la pila de pruebas |
| `SSO_ROBOTS_LOGO_BASE_URL` | Dirección pública con la que se completan los logos: `https://app2.cerdosvoladores.org` |

Van en `config.py`, `.env.example` y el Compose. Si falta el secreto o la dirección de vuelta, las operaciones responden `400` con «El acceso a Robots no está configurado» (`API-5`).

## Orientación

Comprobado en el código de PiarApp el 2026-12-29; el plan final es de quien lo construya.

- **API:** `routes/sso.py`, `services/sso_service.py`, `schemas/sso.py`, `models/sso_codigo.py` y una migración que crea la tabla de códigos. Consultas en el servicio (`ARQ-2`), `response_model` en todo (`API-4`), instantes con zona (`DAT-9`).
- **Roles:** los mismos criterios que `rol_en_club` en `app/dependencies.py`.
- **Copias:** la tabla de códigos no debe entrar en el export lógico.
- **Frontal v2:** ruta en `App.tsx`. En `pages/Acceso.tsx`, `Login` lleva a `/` si ya hay sesión, y `Google`, `PrimerAcceso` e `Invitacion` hacen `nav('/')`: todos tienen que mirar si hay una autorización pendiente. Guardarla en `sessionStorage`, como ya se hace con el `state` de Google.

## Se da por hecho cuando

- [ ] Se completa el recorrido con contraseña y con Google
- [ ] Pasan pruebas con administrador, socio, persona en varios clubes, superadministrador, ajeno a todos los clubes, desactivado en un club y desactivado en PiarApp
- [ ] Un código usado, caducado, con otra dirección o con verificador erróneo da el mismo `400`
- [ ] Dos canjes simultáneos del mismo código: uno bien y otro `400`
- [ ] Una `redirect_uri` alterada nunca redirige
- [ ] Sin credenciales o con otras: `401` en las tres operaciones de servidor
- [ ] Una prueba comprueba que la respuesta contiene **solo** los campos de este documento
- [ ] Sin configurar, las pruebas actuales de PiarApp siguen pasando
- [ ] La migración se aplica desde cero y sobre una base existente

## Fuera de alcance

- Registrar otras aplicaciones, pantalla de permisos o consentimientos guardados.
- *Tokens* para que Robots llame a la API de PiarApp en nombre de la persona.
- Cerrar a la vez la sesión de las dos webs.
- Un rol nuevo en PiarApp para dirigir torneos.

## Compatibilidad

Añadir campos a las respuestas no rompe nada: Robots ignora los que no conoce. Quitar o renombrar campos, o cambiar su significado, exige una versión nueva acordada entre los dos proyectos.
