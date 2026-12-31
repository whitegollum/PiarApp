# Especificaciones Funcionales - PiarApp

> **⚠ No describe lo que PiarApp hace hoy.** Mezcla lo construido con ideas que nunca se hicieron. Por ejemplo, las juntas no existen, las votaciones no tienen más que una ruta vacía y los roles de club son dos, `administrador` y `socio`. Para lo que existe, mira el código y las pruebas; para lo nuevo, las [especificaciones](especificaciones/README.md). Cada sección se corrige cuando se trabaja en su área.


# Especificación Funcional - Plataforma de Gestión de Clubes de Aeromodelismo

## 1.0 Autenticación y Gestión de Clubes

### Autenticación

**Descripción:** Sistema de autenticación con múltiples opciones.

#### Flujo de Instalación Inicial
**Objetivo:** Permitir la configuración del primer administrador del sistema de forma segura y sencilla.

- **Check Automático:** Al cargar la aplicación, se verifica si existen usuarios en la base de datos.
- **Redirección:** Si no hay usuarios, se redirige automáticamente a `/auth/setup-inicial`.
- **Formulario de Setup:**
  - Pide: Nombre Completo, Email, Contraseña (y confirmación).
  - Crea el usuario con rol de **Super Administrador**.
  - Inicia sesión automáticamente.
- **Seguridad:**
  - El endpoint de creación solo funciona si `Count(Usuarios) == 0`.
  - Validación de contraseña segura.

#### Métodos disponibles

- Registro/Login tradicional (email + contraseña)
  - Formulario de registro con email y contraseña
  - Validación de email (confirmación requerida)
  - Creación de cuenta local y gestión de contraseña
- Autenticación federada con Google (OAuth 2.0)
  - Botón "Registrarse/Login con Google"
  - Crear cuenta automáticamente con datos de Google
  - Vincular cuenta Google a cuenta existente local
  - Usar foto de perfil de Google (opcional)
- Recuperación de contraseña por email

- Entrada en Robots (web de torneos) con la cuenta de PiarApp, desde la v2
  - Robots envía a `/autorizar`; se elige «Continuar», «Usar otra cuenta» o «Cancelar»
  - Robots recibe el nombre, los clubes activos y el rol en cada uno; nunca la contraseña ni el email
  - Contrato completo: [peticion-piarapp.md](especificaciones/peticion-piarapp.md)

#### Flujo de Recuperación de Contraseña

**Objetivo:** Permitir al usuario restablecer su contraseña cuando la olvida, mediante un token seguro enviado por email.

1. El usuario hace clic en "¿Olvidaste tu contraseña?" en la pantalla de login.
2. Se muestra formulario pidiendo email (`/auth/recuperar-contrasena`).
3. El backend genera un token opaco (32 bytes, `secrets.token_urlsafe`) con expiración de 1 hora.
4. Se envía email con enlace a `/auth/reset-contrasena?token=xxx`.
5. El usuario abre el enlace → frontend valida el token contra el backend.
6. Si es válido, se muestra formulario de nueva contraseña (mín. 8 caracteres).
7. Al enviar, la contraseña se actualiza y el token se invalida (un solo uso).

**Seguridad:**
- Respuesta genérica siempre ("Si existe una cuenta, se ha enviado un email") para evitar enumeración de usuarios.
- Usuarios registrados solo con Google no reciben email (no tienen contraseña local).
- Token de un solo uso: se borra al usarse o al expirar.
- Hint de email enmascarado en validación (ej: `u***@gmail.com`).

#### Opciones de Registro

**Opción 1: Usar Google OAuth**
1. Clic en "Registrarse con Google"
2. Autorizar acceso a datos básicos (nombre, email, foto)
3. Cuenta creada automáticamente
4. Perfil completado con datos de Google

**Opción 2: Registrarse con Email y Contraseña**
1. Clic en "Registrarse"
2. Introducir email y contraseña fuerte
3. Confirmar email por enlace
4. Completar datos de perfil

#### Funcionalidades

- Login seguro con JWT
- Refresh tokens
- Two-Factor Authentication (2FA) opcional
- Cierre de sesión
- Cambio de contraseña
- Perfil de usuario global (información base)
- Vincular/desvincular Google de cuenta existente

#### Validaciones

- Email válido
- Contraseña fuerte (si usa registro local)
- Confirmación de email para cuentas locales
- Verificación de identidad para operaciones críticas
- Prevención de duplicate accounts (Google + email local)

---

### Gestión de Clubes (Multitenancy)

**Descripción:** Soporte para múltiples clubes independientes en la misma plataforma.

#### Creación de Clubs

- Los superadministradores crean clubes
- Datos básicos: nombre, descripción, dirección
- Se asigna automáticamente un administrador propietario
- Cada club obtiene un código/slug único (ej: `club-aero-madrid`)

#### Afiliación a Clubes

- Un usuario puede ser miembro de múltiples clubes
- Roles diferentes por club (admin, editor, moderador, socio)
- Estado de membresía (activo, pendiente aprobación, suspendido)
- **Solo los administradores pueden añadir usuarios al club**
- Los usuarios NO pueden buscar ni explorar clubes por su cuenta
- Los usuarios NO pueden solicitar unirse a clubes
- Si el usuario está registrado: admin lo añade directamente
- Si el usuario NO está registrado: recibe email de invitación para registrarse
- Sistema valida que la invitación sea válida y única
- Abandono de club (auto-gestión)

#### Personalización por Club

- Logo/Imagen del club
- Colores principales (navbar, botones, temas)
- Ubicación Geográfica (Latitud/Longitud) para clima
- Nombre personalizado
- Descripción y bienvenida
- Datos de contacto (email, teléfono)
- Redes sociales vinculadas
- URL personalizada (subdomain o ruta específica)
- Dominios personalizados (futuro)
- Bandera/Banners personalizados
- Footer personalizado
- Favicon personalizado

#### Configuración del Club

- Siempre requieren aprobación
- Duración de membresía estándar
- Cuota de membresía
- Zona horaria del club
- Idioma por defecto

---

### Panel de Control del Club (Admin)

**Descripción:** Administración de la configuración del club.

#### Funcionalidades

- Ver estadísticas del club (miembros, eventos, etc.)
- Gestionar miembros del club
- Gestion de contraseña de acceso
- Gestionar roles y permisos
- Personalizar apariencia del club
- Ver actividad del club
- Configurar notificaciones
- Exportar datos del club
- Auditoría de cambios

---

### Tema Personalizado por Club

**Descripción:** Colores y estilos específicos por club automáticos.

#### Aplicación

- Color primario y secundario del club
- Logo del club como favicon
- Splash screen con colores del club
- Barra de navegación personalizada
- Estilos de botones según club
- CSS variables dinámicas cambian al cambiar de club
- Modo oscuro opcional (respeta preferencia del SO)
- Tema consistente en toda la app

---

## 1.1 Gestión de Socios

### Registro de Socios

**Descripción:** Permite registrar nuevos miembros en el club.

#### Datos a capturar

- Nombre completo
- Email
- Teléfono
- Fecha de nacimiento
- Dirección
- Fecha de alta en el club
- Estado del socio (activo/inactivo)
- Especialidades (aviones, helicópteros, drones, etc.)

#### Validaciones

- Email único en el sistema
- Campos obligatorios completos
- Mayoría de edad (opcional según normativa)

---

### Actualización de Datos de Socios

**Descripción:** Permite modificar la información de un socio existente.

#### Funcionalidades

- Editar perfil personal
- Actualizar datos de contacto
- Cambiar especialidades
- Actualizar estado del socio
- Cambiar contraseña
- Historial de cambios (auditoría)

#### Permisos

- Los socios pueden actualizar sus propios datos
- Los administradores pueden actualizar datos de cualquier socio

---

### Foto de Carnet de Socio

**Descripción:** Permite a los socios subir y gestionar su foto de carnet.

#### Funcionalidades

- Subir foto de carnet (JPG, PNG)
- Cambiar foto existente
- Visualizar foto en el perfil
- Descargar foto de carnet (solo socio propietario y administradores)
- Formato recomendado: 200x240px mínimo
- Tamaño máximo: 5MB

#### Validaciones

- Validar formato de imagen
- Validar tamaño
- Verificar que sea una foto de rostro (opcional - validación manual)

#### Almacenamiento

- Guardar en carpeta segura del servidor
- Nombre de archivo: `{socio_id}_{timestamp}.{ext}`
- Generar thumbnail para listados

---

### Listado y Búsqueda de Socios

**Descripción:** Visualizar y buscar socios del club.

#### Funcionalidades

- Listar todos los socios activos
- Búsqueda por nombre
- Búsqueda por especialidad
- Búsqueda por estado
- Filtros combinados
- Exportar listado (CSV/Excel)

---

### Declaración Responsable de Seguro y Carnet de Piloto

**Descripción:** Los socios declaran bajo su responsabilidad tener seguro y carnet de piloto vigente.

#### Datos a capturar

- Declaración de tener seguro RC (responsabilidad civil) vigente
- Fecha de vigencia del seguro
- Aseguradora (opcional - para referencia)
- Declaración de tener carnet de piloto vigente
- Tipo de carnet (básico, avanzado, profesional, etc.)
- Número de carnet (opcional)
- Fecha de vencimiento del carnet
- Aceptación de términos y responsabilidades

#### Validaciones

- Ambas declaraciones deben estar aceptadas para volar
- Alertas si las fechas de vigencia están próximas a vencer
- No permitir vuelo si alguna documentación está vencida

#### Auditoría

- Registro de fecha de declaración
- Histórico de cambios
- Alertas automáticas 30 días antes del vencimiento

---

### Sección de Ayuda sobre Seguro y Carnet de Piloto

**Descripción:** Información para socios sobre cómo obtener y renovar documentación.

**Configuración por club:**
- El contenido se gestiona en Markdown desde la administración del club.
- Visible en la pantalla de documentación del usuario como vínculo.

#### Contenido

- Guía: Cómo obtener carnet de piloto
  - Requisitos legales
  - Pasos a seguir
  - Instituciones/organismos competentes
  - Costos estimados
  - Links externos útiles
- Guía: Cómo obtener seguro de responsabilidad civil
  - Tipos de seguros disponibles
  - Aseguradoras recomendadas
  - Costos aproximados
  - Coberturas principales
  - Proceso de contratación
- Reglas del club
- FAQ (Preguntas frecuentes)
- Videos tutoriales (opcional)
- Contacto de administrador para dudas

---

## 1.3 Contraseña de Acceso a Instalaciones

### Ver Contraseña de Acceso

**Descripción:** Los socios pueden consultar la contraseña actual para acceder a las instalaciones.

#### Funcionalidades

- Visualizar contraseña actual (solo para socios activos)
- Mostrar/ocultar contraseña en pantalla
- Indicador de fecha del último cambio
- Notificación automática cuando la contraseña cambia

#### Permisos

- Solo socios activos pueden ver la contraseña
- Socios inactivos no tienen acceso
- Los administradores siempre ven la contraseña actual

---

### Gestionar Contraseña de Instalaciones

**Descripción:** Los administradores pueden cambiar la contraseña de acceso periódicamente.

#### Funcionalidades

- Cambiar contraseña actual
- Crear comentario/nota sobre el cambio (ej: "Cambio mensual enero")
- Programar alertas para cambio de contraseña

#### Auditoría

- Registrar quién cambió la contraseña y cuándo
- Almacenar historial completo de cambios

#### Notificaciones

- Notificación en la app

---

## 1.4 Noticias y Anuncios

### Crear Noticias

**Descripción:** Los administradores pueden publicar noticias y anuncios.

#### Datos a capturar

- Título
- Contenido
- Categoría (evento, anuncio, resultado, otro)
- Imagen/Multimedia (opcional)
- Fecha de publicación
- Estado (borrador/publicada/archivada)
- Autor

#### Funcionalidades

- Guardar como borrador
- Programar publicación
- Destacar noticias importantes

---

### Visualizar Noticias

**Descripción:** Los socios pueden ver las noticias publicadas.

#### Funcionalidades

- Timeline de noticias ordenadas por fecha (newest first)
- Filtrar por categoría
- Búsqueda de noticias
- Marcar como favorita

---

## 1.5 Asistente Virtual (Agente Nativo — Piarabot)

### Chat con el Asistente

**Descripción:** Los usuarios pueden interactuar con un asistente virtual inteligente (Piarabot) para resolver dudas sobre gestión, normativas o uso de la plataforma. El agente está integrado directamente en el backend, sin dependencias externas.

#### Funcionalidades

- **Chat Interactivo:** Ventana de chat disponible en la interfaz del club.
- **Sesiones Persistentes:** Historial completo de conversaciones almacenado en BD, aislado por usuario y club.
- **Tool Use:** El agente puede consultar datos del sistema (clubes, miembros, eventos) usando tools internas.
- **Personalidad Configurable:** El superadmin puede editar los archivos de personalidad (identity, soul, tools, agents) vía API.
- **Multi-Provider:** Soporte para OpenAI API Key, OpenAI OAuth y GitHub Copilot (extensible).

#### Integración

- Comunicación vía HTTP REST (`POST /api/chat/send`).
- Autenticación JWT estándar del usuario.
- Sesiones aisladas por `user_id` + `club_id` con ownership checks.
- Configuración de modelo/provider gestionable por superadmin (`/api/admin/agent/config`).

#### Tipos de Consultas Soportadas

- Ayuda sobre el uso de la aplicación.
- Consulta de clubes, miembros y eventos del usuario (via tools).
- Información general sobre aeromodelismo.
- Consultas específicas del contexto del club activo.

#### Administración (Superadmin)

- Cambiar provider LLM (OpenAI ApiKey, OAuth, GitHub Copilot).
- Seleccionar modelo (gpt-4o, gpt-4o-mini, gpt-4.1, etc.).
- Ajustar max_tokens y temperatura.
- Habilitar/deshabilitar el agente globalmente.
- Editar archivos de personalidad (identity.md, soul.md, tools.md, agents.md).
- Comentarios en noticias
- Notificaciones de nuevas noticias

---

### Gestionar Noticias

**Descripción:** Permite a administradores gestionar noticias.

#### Funcionalidades

- Editar noticia publicada
- Archivar noticias
- Eliminar noticias
- Cambiar visibilidad (público/solo socios)

---

## 1.5 Eventos Programados

### Crear Eventos

**Descripción:** Administradores pueden crear y programar eventos del club.

#### Datos a capturar

- Nombre del evento
- Descripción detallada
- Tipo de evento (volar en grupo, competición, formación, social, otro)
- Fecha inicio
- Duración
- Hora inicio
- Ubicación/Lugar
- Imagen/Banner
- Requisitos (carnet vigente, seguro, especialidad mínima, etc.)
- Contacto responsable del evento

#### Funcionalidades

- Estado (no iniciado, en curso, finalizado, cancelado)
- Publicar o guardar como borrador
- Permitir comentarios
- Archivos/recursos del evento (PDF, videos, etc.)

---

### Visualizar Eventos

**Descripción:** Los socios ven calendario de eventos próximos.

#### Funcionalidades

- Calendario visual (mes, semana, día)
- Listado de próximos eventos
- Búsqueda por tipo/categoría
- Ver detalles del evento

---

### Participar en Eventos

**Descripción:** Los socios se apuntan/desapuntan de eventos.

#### Funcionalidades

- Registrarse en evento
- Cancelar registro
- Lista de participantes (visible según configuración)
- Validación de requisitos antes de apuntarse
- Notificaciones de cambios en evento
- Exportar archivo iCal para calendario personal
- Recordatorio automático antes del evento (24h, 48h)

---

### Gestionar Participantes

**Descripción:** Administrador gestiona participantes de evento.

#### Funcionalidades

- Ver lista de inscritos
- Confirmar/rechazar inscripción (si es moderada)
- Desbanear socio si es necesario
- Registrar asistencia real
- Exportar lista de participantes
- Enviar comunicados a inscritos

---

## 1.6 Juntas del Club

### Convocar Junta

**Descripción:** Los administradores convocan juntas del club.

#### Datos a capturar

- Título/Asunto de la junta
- Descripción/Orden del día
- Fecha y hora programada
- Ubicación (presencial/virtual/híbrida)
- Convocatoria (documento PDF/Word adjunto)

#### Funcionalidades

- Escribir orden del día
- Adjuntar convocatoria (documento oficial)
- Programar recordatorios automáticos
- Solicitar confirmación de asistencia (RSVP)

---

### Notificación de Junta

**Descripción:** Socios reciben notificación de junta convocada.

#### Funcionalidades

- Email con convocatoria y orden del día
- Notificación en la app
- Ícono/badges en secciones relevantes
- Recordatorio automático (semana antes, día antes)
- Enlace directo a detalles de la junta
- Opción de confirmar asistencia (RSVP)

---

### Votación en Junta

**Descripción:** Sistema de votación durante/después de la junta.

#### Funcionalidades

- Crear votación específica para junta
- Votación obligatoria antes de finalizar junta
- Temas a votar (mociones, decisiones, etc.)
- Tipo de votación (simple Sí/No, múltiples opciones)
- Plazo de votación
- Quórum requerido (ej: 60% de asistencia)
- Requisito de mayoría (ej: 2/3 de votos)
- Resultados visibles solo después de cerrar votación

#### Restricciones

- Solo socios activos pueden votar
- Un voto por socio por moción
- Opción anónima disponible

---

### Acta de Junta

**Descripción:** Documento que resume decisiones y acuerdos.

#### Datos a capturar

- Fecha y hora de realización
- Asistentes (lista)
- Ausentes justificados/injustificados
- Quórum alcanzado (número y porcentaje)
- Orden del día tratado
- Decisiones adoptadas
- Votaciones realizadas y resultados
- Acuerdos tomados
- Próxima fecha de junta (si se define)
- Firma/aprobación del acta

#### Generación automática

- Propuesta de acta generada automáticamente
- Admin puede editar antes de finalizar
- Resumen de votaciones incluido automáticamente

#### Funcionalidades

- Descargar acta en PDF
- Descargar acta en Word (editable)
- Enviar acta a todos los socios por email
- Publicar acta en apartado de documentos del club
- Marcar acta como aprobada en siguiente junta
- Adjuntar fotos/documentos adicionales

---

### Histórico de Juntas

**Descripción:** Registro completo de todas las juntas celebradas.

#### Funcionalidades

- Listar juntas por fecha (más recientes primero)
- Filtrar por estado (convocada, realizada, suspendida)
- Filtrar por año o período
- Ver convocatoria original
- Ver acta finalizada
- Ver listado de votaciones y resultados
- Ver asistentes confirmados
- Descargar documentos (convocatoria, acta)
- Buscar juntas por palabra clave (orden del día)
- Estadísticas (asistencia media, votaciones más debatidas)

#### Acceso

- Todos los socios pueden ver histórico
- Solo admins pueden editar/eliminar registros
- Auditoría de cambios en actas

---

### Calendario de Juntas

**Descripción:** Vista de calendario con juntas programadas.

#### Funcionalidades

- Visualización en calendario (mes/semana)
- Próximas juntas destacadas
- Indicador de votación pendiente
- Sincronización con calendario personal (iCal)
- Notificación cuando faltan días para junta
- Estado visual (convocada, en curso, finalizada)

---

## 1.7 Tienda/Productos del Club

> **Estado de Implementación (Marzo 2026):**  
> ✅ **Fase 1 - CRUD Básico COMPLETADO:**  
> - Backend: Modelo ProductoAfiliacion, endpoints CRUD completos  
> - Frontend: Panel de administración (crear/editar/eliminar), catálogo para socios, activar/desactivar productos  
> - Validación: HTML5 + backend (campos obligatorios, longitudes)  
>  
> 🔜 **Pendiente para Fase 2:**  
> - Filtros (categoría, plataforma, búsqueda)  
> - Estadísticas de clicks y seguimiento de ingresos  
> - Favoritos, compartir, indicador de popularidad  
> - Categorización y sistema de borradores  

### Publicar Productos

**Descripción:** Administradores publican productos recomendados con código de referencia.

#### Datos a capturar

- Nombre del producto
- Descripción
- Imagen del producto
- Plataforma (Amazon, AliExpress, otra)
- Código de referencia/Enlace afiliado
- Precio aproximado
- Categoría (accesorios, repuestos, herramientas, otro)
- Por qué es recomendado (descripción de utilidad)

#### Funcionalidades

- Guardar como borrador
- Publicar producto
- Editar producto publicado
- Archivar/dejar de promocionar
- Ver estadísticas de clicks
- Seguimiento de ingresos por referencia (si plataforma lo permite)

---

### Visualizar Tienda

**Descripción:** Los socios ven productos disponibles.

#### Funcionalidades

- Catálogo de productos activos
- Filtrar por categoría
- Filtrar por plataforma (Amazon, AliExpress, etc.)
- Búsqueda por nombre
- Ver detalles del producto
- Enlace directo a tienda (código de referencia incluido)
- Compartir producto
- Guardar producto como favorito
- Indicador de popularidad ("X socios interesados")

---

### Sistema de Redirección con Cookie de Afiliación (AliExpress)

> **Estado de Implementación (Mayo 2026):**  
> ✅ **COMPLETADO:**  
> - Backend: endpoint `/go` de redirección, validación de URLs, normalización de tracking params  
> - Frontend: helper `affiliateUrl()` integrado en catálogo y detalle de club  
> - Admin: panel de configuración y estadísticas en `/admin/afiliacion`  
> - Seguridad: protección XSS, prevención open-redirect, bloqueo de links de afiliados de terceros  
>  
> 🔜 **Pendiente:**  
> - Migrar a AliExpress Affiliate API (Open Platform) cuando se aprueben credenciales  

**Descripción:** Cuando un socio pulsa un producto de AliExpress publicado en la tienda del club, el sistema asienta una cookie de afiliación del club antes de redirigir al producto, generando ingresos para el club.

#### Flujo de Redirección

1. Socio pulsa "Ver Producto" en un producto de AliExpress
2. Se registra el click (estadísticas)
3. Se abre la URL `/go?to={url_producto}` en nueva pestaña
4. Página intermedia abre el banner de afiliación (`s.click.aliexpress.com`) en ventana nueva (drop de cookie)
5. Tras 1.2s se cierra el banner y redirige al producto en AliExpress
6. Fallback: si el popup es bloqueado, el usuario pulsa botón manual

#### Validación de URLs al Crear/Editar Productos

- Solo se aceptan URLs de dominios `*.aliexpress.com`
- Se rechazan URLs de `s.click.aliexpress.com` (links de afiliación de terceros)
- Se normalizan automáticamente eliminando parámetros de tracking (`utm_*`, `spm`, `aff_*`, etc.)

#### Configuración Administrable (Superadmin)

- **URL del banner**: configurable desde `/admin/afiliacion`
- **Toggle habilitado/deshabilitado**: si se deshabilita, los links redirigen directamente sin pasar por el banner
- Persistencia en `SystemConfig` (base de datos)

#### Estadísticas (Panel Admin)

- Total de clicks en todos los productos
- Total de productos / productos activos
- Top productos por clicks (tabla con nombre, proveedor, club, clicks)
- Estadísticas agrupadas por club
- Estadísticas agrupadas por proveedor

#### Endpoints

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/go?to={url}` | No | Página intermedia de redirección (HTML público) |
| GET | `/api/admin/config/afiliacion` | Superadmin | Obtener configuración de afiliación |
| PUT | `/api/admin/config/afiliacion` | Superadmin | Actualizar configuración |
| GET | `/api/admin/config/afiliacion/stats` | Superadmin | Estadísticas de uso |

#### Seguridad

- Protección contra open-redirect: solo permite URLs de `*.aliexpress.com`
- Escape XSS: HTML-safe JSON encoding en la página intermedia
- Bloqueo de links de afiliación de terceros al crear productos
- Headers: `Cache-Control: no-store`, `X-Robots-Tag: noindex`, `Referrer-Policy: no-referrer`

#### Limitaciones Conocidas

- Safari iOS (ITP): cookie de terceros bloqueada, atribución <10%
- Firefox: restricciones similares, atribución limitada
- Chrome desktop: mejor tasa (~50-70%)
- Popup blockers: fallback a botón manual

---

## 1.8 Sistema de Votaciones

### Crear Votaciones

**Descripción:** Los administradores pueden crear votaciones y encuestas.

#### Datos a capturar

- Título de la votación
- Descripción/Contexto
- Opciones de voto (múltiples)
- Tipo de votación (simple, múltiple)
- Fecha de inicio
- Fecha de fin
- Visible/oculta

#### Validaciones

- Mínimo 2 opciones
- Fechas coherentes

---

### Participar en Votaciones

**Descripción:** Los socios pueden participar en votaciones.

#### Funcionalidades

- Visualizar votaciones activas
- Emitir voto (una sola vez por votación)
- Ver resultados en tiempo real (si está habilitado)
- Historial personal de votaciones

#### Restricciones

- Solo socios activos pueden votar
- Un voto por socio por votación
- No permitir cambio de voto (según configuración)

---

### Gestionar y Ver Resultados

**Descripción:** Administradores visualizan y cierran votaciones.

#### Funcionalidades

- Ver participación en tiempo real
- Ver resultados detallados (gráficos)
- Editar votación (si no ha comenzado)
- Cerrar votación anticipadamente
- Exportar resultados
- Resultados anónimos (sin saber quién votó qué)

---

## 1.9 Control de Acceso y Permisos

### Roles Globales (para toda la plataforma)

- **Superadministrador:** gestionar clubes, usuarios globales
- **Usuario regular:** puede crear/unirse a múltiples clubes

### Roles por Club (específicos de cada club)

- **Propietario/Administrador:** acceso total al club
- **Editor de noticias:** crear/editar noticias
- **Moderador:** gestionar comentarios y participantes
- **Gestor de eventos:** crear/editar eventos
- **Tesorero:** gestionar ingresos y finanzas
- **Socio activo:** acceso completo a funcionalidades
- **Socio inactivo:** acceso limitado
- **Visitante:** solo lectura de contenido público

### Niveles de Acceso

- Por club (cada usuario tiene rol diferente por club)
- Por sección (algunos roles pueden tener acceso limitado a secciones)
- Herencia de permisos (padre-hijo para subroles)

---

## 1.10 Notificaciones

### Tipos de notificaciones

- Nueva noticia publicada
- Nueva votación abierta
- Votación por cerrar (recordatorio)
- Respuestas a comentarios
- Cambios en datos de perfil

---

## 1.11 Gestión de Tareas Comunes

### Crear Tareas

**Descripción:** Los administradores pueden crear y listar tareas comunes que necesitan ser realizadas en el club o instalaciones.

#### Datos a capturar

- Nombre de la tarea (ej: "Limpiar zona de despegue")
- Descripción detallada (ej: "Se necesita desbrozar la parte delantera y retirar escombros.")
- Prioridad (Baja, Media, Alta, Crítica)
- Categoría (Mantenimiento, Mejora, Limpieza, Evento, Otro)
- Ubicación (ej: "Pista Principal", "Taller", "Área social")
- Materiales/Herramientas necesarias (lista opcional)
- Fecha límite sugerida (opcional)

#### Funcionalidades

- Guardar como borrador
- Publicar/Activar tarea
- Editar tarea (solo admin)
- Archivar tarea completada/cancelada

---

### Visualizar y Asignar Tareas

**Descripción:** Los socios pueden visualizar las tareas activas y solicitar ser asignados a su ejecución, especificando la fecha y los colaboradores.

#### Funcionalidades para Socios

- Listado de tareas activas pendientes de asignación
- Filtro por prioridad/categoría

**Solicitud de Asignación:**
1. El socio selecciona la tarea
2. Indica la fecha de ejecución orientativa
3. Añade a los colaboradores que ayudarán (deben ser socios activos)
4. Restricción: el equipo (solicitante + colaboradores) no puede superar las cuatro (4) personas en total
5. Envío de la solicitud a administración

#### Funcionalidades para Administradores

- Listado de tareas con estado (Pendiente de Asignación, Asignada, En Curso, Finalizada)
- Ver solicitudes de asignación
- Aprobar/Rechazar la solicitud de asignación
- Asignar la tarea directamente a un socio
- Modificar la fecha de ejecución de una tarea asignada

---

### Seguimiento de Tareas

**Descripción:** Herramientas para seguir el progreso de las tareas asignadas.

#### Funcionalidades

- Estado de la tarea (Asignada, En Curso, Completada)
- Socio responsable y lista de colaboradores
- Campo de comentarios/actualizaciones de progreso
- Alerta si la fecha de ejecución se acerca y la tarea no está marcada como "En Curso"

#### Notificaciones

- Al socio responsable: tarea asignada/aprobada
- A los colaboradores: invitación/confirmación de participación en la tarea
- A los administradores: solicitud de asignación recibida

---

## 1.12 Auditoría, seguridad y cumplimiento

### Auditoría

- Registro de cambios en datos sensibles (roles, membresías, contraseña de instalaciones, actas, configuraciones críticas).
- Trazabilidad de acciones administrativas.

### Seguridad

- Comunicación cifrada extremo cliente-servidor.
- Contraseñas no almacenadas en texto plano.
- Tokens y credenciales protegidas.
- Validación de permisos en cada operación.

### RGPD

- Descarga de datos personales.
- Políticas de minimización y privacidad.
- Derecho al olvido conforme normativa aplicable.
- Separación de datos por club en el tratamiento funcional.

---

## 1.13 Visualización de Cámara en Vivo

### Descripción General

Sistema de visualización de cámaras RTSP/HLS en tiempo real integrado en la página principal de cada club. Permite a los miembros ver en directo las condiciones del campo de vuelo, actividad actual, condiciones meteorológicas visuales, etc.

### Configuración de Cámara

**Administradores del club pueden:**
- Configurar URL de streaming RTSP/HLS desde el panel de edición del club
- Actualizar o eliminar la URL en cualquier momento
- URL almacenada en campo `rtsp_url` del modelo Club (máx. 500 caracteres)
- Soporte para múltiples formatos de streaming

**Formatos Soportados:**
- ✅ **HLS (HTTP Live Streaming)** - Archivos .m3u8 (Recomendado)
  - Mejor compatibilidad con navegadores
  - Baja latencia configurable
  - Ejemplo: `https://stream.club.com/hls/live.m3u8`
- ✅ **HTTP(S) Directo** - Video MP4/WebM
  - Para streams HTTP directos
  - Ejemplo: `https://camara.club.com/stream.mp4`
- ⚠️ **RTSP Nativo** - No soportado directamente
  - Requiere conversión a HLS mediante servidor de streaming
  - Usar ffmpeg, nginx-rtmp, Wowza u similar

### Visualización para Miembros

**Ubicación:**
- Frontal clásico: pestaña "Resumen" de la página principal del club, al final, antes del chat del asistente. Visible solo si hay URL configurada
- Versión 2: botón **Cámara** de Inicio. Si el club tiene webcams, está dentro de esa pantalla como **En directo** (sección 1.14)

**Características del Reproductor:**
- Aspect ratio 16:9 automático
- Controles HTML5 nativos:
  - Play/Pause
  - Control de volumen
  - Pantalla completa
  - Barra de progreso
- Autoplay con mute (si permitido por navegador)
- Indicador visual del tipo de stream (HLS, Directo, RTSP)
- Diseño oscuro profesional
- Responsive: Se adapta a móviles y tablets

**Manejo de Errores:**
- Mensajes descriptivos si falla la carga
- Indicación de problemas de red o configuración
- Sugerencias de solución según tipo de error:
  - Error de autenticación SMTP
  - Error de conexión al servidor
  - Problemas TLS/SSL
  - Timeout

### Tecnologías Utilizadas

**Frontend:**
- **hls.js** - Librería para reproducción HLS en navegadores no nativos
- Safari: Soporte HLS nativo sin librería
- HTML5 Video API para streams directos

**Backend:**
- Campo `rtsp_url` en modelo `Club`
- Validación de URL en schemas Pydantic
- Almacenamiento en SQLite/PostgreSQL

### Casos de Uso

1. **Visualización de condiciones meteorológicas:**
   - Cámara apuntando al cielo y campo
   - Miembros verifican viento antes de ir al campo

2. **Actividad en directo:**
   - Ver si hay otros miembros volando
   - Evaluar afluencia antes de desplazarse

3. **Eventos y competiciones:**
   - Retransmisión en vivo de competiciones
   - Familiares pueden ver desde casa

4. **Seguridad:**
   - Monitoreo de instalaciones
   - Verificación de accesos

### Límites y Restricciones

- **Configuración:** Solo administradores del club
- **Visualización:** Todos los miembros del club
- **Privacidad:** PiarApp no graba este vídeo en directo. Las cámaras que envían fotos son otra función, y sí se archivan: sección 1.14
- **Rendimiento:** Depende del servidor de streaming externo
- **Ancho de banda:** Responsabilidad del club propietario de la cámara

### Recomendaciones Técnicas

**Para implementar una cámara permanente:**
1. **Cámara IP** con salida RTSP
2. **Servidor de conversión** (ffmpeg en servidor o Raspberry Pi):
   ```bash
   ffmpeg -i rtsp://camara.local/stream \
     -c:v libx264 -preset ultrafast \
     -f hls -hls_time 2 -hls_list_size 3 \
     output.m3u8
   ```
3. **Servidor web** (nginx) para servir archivos .m3u8
4. **HTTPS:** Requerido para autoplay en navegadores modernos

**Alternativas comerciales:**
- YouTube Live (URL embed)
- Wowza Cloud
- Amazon CloudFront + MediaLive
- Azure Media Services

---

## 1.14 Archivo de imágenes de las cámaras

Aparte del vídeo en directo, PiarApp admite hasta dos cámaras que envían una foto por minuto, o a las que se la pide. **PiarApp guarda esas imágenes hasta un año.**

| Antigüedad | Qué se conserva |
|---|---|
| Hoy y ayer | Una imagen por minuto |
| De 2 a 8 días | Una por hora |
| De 9 a 365 días | Cinco al día: hacia las 9, 11, 13, 15 y 17 h |

Así queda con la limpieza diaria activada. Recién instalada solo simula, y no borra nada hasta que se activa en el servidor. Si se llena el espacio reservado, se borran las más antiguas aunque la limpieza esté en simulación.

- **Qué se puede obtener:** la imagen más reciente, con su hora, y tres animaciones en vídeo: último día, último mes y último año.
- **Quién:** los socios activos del club, con sesión. No hay direcciones públicas.
- **Cómo:** `GET /api/clubes/{club_id}/camaras/{numero}/imagen?vista=reciente|dia|mes|anio`. Qué webcams hay y la hora de su última imagen: `GET /api/clubes/{club_id}/camaras/ultimas`. El frontal clásico no las enseña.
- **Dónde se ven, en la versión 2:** Inicio muestra la última foto de cada webcam, con su hora y un aviso si tiene más de 10 minutos, y busca otra cada 5 minutos. Al tocarla se abre **Webcams**, que también está en el menú **Club**: ahí se actualiza cada minuto y están las tres animaciones. El botón **Cámara** de Inicio abre esa misma pantalla, con el vídeo en directo como una vista más si el club lo tiene. Sin webcams, la tarjeta no aparece y el botón abre el vídeo en directo.
- **De dónde salen sus fotos:** en la versión 2, en Configuración → Campo, un administrador del club elige para cada cámara **Desactivada**, **FTP** (la cámara las envía) o **HTTP** (PiarApp las pide a una dirección). Cada una usa una sola vía, y lo que llegue por la otra se borra. Al cambiar, las fotos guardadas se conservan. La dirección se guarda cifrada y no se vuelve a enseñar.
- **Asignar una cámara a un club:** solo un superadministrador, en la misma pantalla, que le dice cuántas fotos hay esperando. La contraseña del FTP se crea en el servidor: una ventana de ayuda da los comandos.
- **Copia de seguridad:** no incluye las imágenes ni las animaciones.

La puesta en marcha está en [DEPLOYMENT.md](DEPLOYMENT.md).

---

## 1.15 Canales de vuelo

Cada club tiene ocho canales de vídeo, numerados por frecuencia como los de RaceBand (R1 a R8). Los pilotos entran en uno para que los demás los vean, y marcan cuándo despegan y aterrizan. El panel se actualiza cada 5 segundos.

- **Quién:** los socios activos, con su cuenta, y los invitados, con el pase del QR, que solo vale para ese club. Funciona igual en la versión 2 y en el frontal clásico.
- **Gafas:** cada piloto elige las suyas y ve los canales con los nombres y las frecuencias de ese sistema. Hay siete: Analógico, DJI O4 (Race), HDZero, DJI Vista / Air Unit, DJI O3, DJI O4 y Walksnail. Sin elegirlas no se puede entrar en un canal. Se guardan en el dispositivo.
- **Turnos:** varios pilotos pueden estar en el mismo canal, pero solo uno en el aire. O4-5 y O4-6, de DJI O4, son dos frecuencias del canal 5 y se usan a la vez.

**Interferencias entre analógicos y digitales.** Todas las gafas son digitales salvo Analógico. Un analógico y un digital se interfieren si sus canales son vecinos, es decir, si sus números se diferencian en 1:

| Situación | Qué pasa |
|---|---|
| Alguien de la otra tecnología está en un canal vecino | El canal se ve ocupado y dice con quién interfiere. Se puede entrar |
| Además, está volando | No se puede despegar. Aterrizar se puede siempre |
| No se sabe la tecnología de alguno de los dos, porque entró con una versión antigua | Avisa de una posible interferencia y deja despegar |
| Los dos son analógicos, o los dos digitales | Nada |

- **Quién decide:** el servidor, al despegar. Si lo rechaza, dice quién vuela y en qué canal.
- **Cambio de gafas dentro de un canal:** los demás lo ven en la siguiente actualización. En vuelo no se puede pasar de analógico a digital, ni al revés.
- **Vaciado:** a diario se vacían los canales de los socios y se borran los pases de invitado con más de 24 horas sin actividad. La tecnología se borra al salir del canal.

Los requisitos están en [canales-requisitos.md](especificaciones/canales-requisitos.md).

---

## 8.0 Tareas Comunitarias con Ranking y Premios

### Descripción General
Sistema de tareas comunitarias por club que permite a los administradores crear tareas con puntuación, a los miembros inscribirse, y mantener un ranking con premios por periodo configurable.

### Flujo Principal
1. **Admin crea tarea** con título, descripción, puntos, categoría, prioridad, fecha límite y plazas.
2. **Miembros se inscriben** a la tarea (verificando plazas disponibles y fecha límite).
3. **Admin aprueba/rechaza** la tarea:
   - **Aprobar**: Se asignan puntos a todos los participantes + alerta in-app.
   - **Rechazar**: Se registra motivo, sin puntos.
4. **Ranking automático** por puntos acumulados.
5. **Periodos y premios**: Admin define periodos (mensual/trimestral/semestral/anual), crea premios por posición, cierra periodo (cálculo automático de ganadores) y confirma premios.

### Modelo de Datos

| Tabla | Campos clave |
|-------|-------------|
| `tareas_comunitarias` | id, club_id, titulo, descripcion, puntos, categoria, prioridad, fecha_limite, max_participantes, estado, motivo_rechazo, creador_id |
| `participantes_tarea` | id, tarea_id, usuario_id, fecha_inscripcion, puntos_otorgados |
| `puntuaciones_usuario` | id, club_id, usuario_id, tarea_id, puntos, fecha |
| `periodos_premios` | id, club_id, nombre, fecha_inicio, fecha_fin, tipo, estado |
| `premios` | id, periodo_id, club_id, nombre, descripcion, posicion, usuario_id, confirmado |

### Estados de Tarea
- `abierta` → Acepta inscripciones
- `en_progreso` → En ejecución
- `completada` → Aprobada, puntos asignados
- `rechazada` → Admin rechazó con motivo
- `expirada` → Fecha límite superada

### API Endpoints

#### Tareas (`/api/clubes/{club_id}/tareas-comunitarias`)
| Método | Ruta | Acceso | Descripción |
|--------|------|--------|-------------|
| POST | `/` | Admin | Crear tarea |
| GET | `/` | Miembros | Listar tareas (filtros: estado, categoría, prioridad) |
| GET | `/{tarea_id}` | Miembros | Detalle tarea con participantes |
| PUT | `/{tarea_id}` | Admin | Actualizar tarea |
| DELETE | `/{tarea_id}` | Admin | Eliminar tarea |
| POST | `/{tarea_id}/inscribirse` | Miembros | Inscribirse |
| DELETE | `/{tarea_id}/inscribirse` | Miembros | Desinscribirse |
| POST | `/{tarea_id}/aprobar` | Admin | Aprobar y asignar puntos |
| POST | `/{tarea_id}/rechazar` | Admin | Rechazar (body: motivo) |

#### Ranking (`/api/clubes/{club_id}/ranking`)
| Método | Ruta | Acceso | Descripción |
|--------|------|--------|-------------|
| GET | `/` | Miembros | Ranking general |
| GET | `/periodo/{periodo_id}` | Miembros | Ranking por periodo |

#### Periodos y Premios (`/api/clubes/{club_id}/periodos-premios`)
| Método | Ruta | Acceso | Descripción |
|--------|------|--------|-------------|
| POST | `/` | Admin | Crear periodo |
| GET | `/` | Miembros | Listar periodos |
| GET | `/{periodo_id}` | Miembros | Detalle periodo con premios |
| POST | `/{periodo_id}/cerrar` | Admin | Cerrar y calcular ganadores |
| POST | `/{periodo_id}/confirmar` | Admin | Confirmar premios |
| POST | `/{periodo_id}/premios` | Admin | Crear premio |

### Reglas de Negocio
- Un usuario no puede inscribirse dos veces a la misma tarea.
- No se puede inscribir si las plazas están llenas.
- No se puede inscribir si la fecha límite ha pasado.
- Al aprobar, se genera un registro en `puntuaciones_usuario` y una alerta in-app por cada participante.
- Al cerrar un periodo, el sistema asigna automáticamente los usuarios ganadores a los premios según posición en ranking.
- Admin debe confirmar premios antes de que sean visibles como "publicados".

### Frontend
- **Páginas**: ClubTareas, TareaDetail, CreateTarea, EditTarea, ClubRanking, AdminPremios
- **Componentes**: TareaCard, TareaList (con filtros), RankingTable, PremioCard
- **Navegación**: Acceso desde menú hamburguesa del club (Tareas Comunitarias, Ranking, Gestionar Premios)



