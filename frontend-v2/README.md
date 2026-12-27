# PiarApp v2

Nuevo frontal de PiarApp con el rosa del logo. Usa la misma API que `frontend/`, vive en su propia carpeta y se despliega en su propio contenedor. El diseño de partida está en `mockup/app.html`, en su morado original.

## Probar en local

Levanta un backend aparte, con su propia base de datos vacía:

```
docker compose -f frontend-v2/docker-compose.local.yml up -d --build
node frontend-v2/scripts/datos-prueba.mjs
```

Abre http://localhost:5182. Las cuentas de prueba están en `scripts/datos-prueba.mjs`. Para borrarlo todo, datos incluidos:

```
docker compose -f frontend-v2/docker-compose.local.yml down -v
```

Para probar también el acceso con Google, define `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` antes de levantarla y autoriza en Google `http://localhost:5182/auth/google/callback`.

## Desarrollar

Con la pila local en marcha, `npm install` y después (PowerShell): `$env:API_TARGET='http://localhost:5182'; npm run dev`. Se abre en http://localhost:5180. `npm test` pasa las pruebas y `npm run build` comprueba los tipos y compila.

## Desplegar en el servidor

**La v2 usa el backend y los datos reales.** Lo que se crea o se borra en ella cambia también en la versión clásica.

1. El dominio es `app2.cerdosvoladores.org` y tiene que apuntar al servidor.
2. En el `.env` de la raíz ya debe estar `GOOGLE_CLIENT_ID`, el mismo de la versión clásica. Puedes añadir:

   | Variable | Valor |
   |---|---|
   | `V2_HOST` | Solo si cambia el dominio, sin `https://` |
   | `V2_CLASSIC_URL` | URL de la versión clásica. Opcional: añade en Perfil el enlace a la administración global |
   | `PIAR_NETWORK` | Red del backend, si no se llama `piarapp_piar-network` (mírala con `docker network ls`) |

3. En la consola de Google Cloud, en el cliente OAuth que ya usa la app, añade esta URI de redirección autorizada: `https://app2.cerdosvoladores.org/auth/google/callback`. Sin ella, Google responde `redirect_uri_mismatch`.
4. Arranca solo este contenedor:

   ```
   docker compose --env-file .env -f frontend-v2/docker-compose.yml up -d --build
   ```

Para retirarla: `docker compose --env-file .env -f frontend-v2/docker-compose.yml down`. La versión clásica no se entera.

## Qué no incluye

- Las pantallas globales de superadministrador (`/admin`): siguen en la versión clásica.
- Los enlaces de los emails abren la versión clásica, porque salen de `FRONTEND_URL` en el backend.
