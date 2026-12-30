# PiarApp: guía para agentes

Gestión de clubes de aeromodelismo. FastAPI en `backend/`, React en `frontend-v2/` (el actual) y `frontend/` (el clásico, que se mantiene). Dominio, interfaz y documentación, en español.

## Antes de programar

PiarApp sigue SDD. El proceso está en [docs/especificaciones/README.md](docs/especificaciones/README.md), con el índice y el estado de cada función.

1. Lee [CONSTITUTION.md](CONSTITUTION.md). Está escrita como si el proyecto fuera nuevo, pero sus reglas valen aquí. Las excepciones aceptadas y lo que queda por corregir están en [docs/PLAN_CONSTITUCION.md](docs/PLAN_CONSTITUCION.md).
2. Mira en el proceso si el cambio necesita especificación. Si la necesita y no está aprobada, escríbela o complétala y **para hasta que la persona la apruebe**. No la des por aprobada tú.
3. Construye un solo paso del diseño por rama y PR. Si algo no encaja con lo escrito, para y propón corregir el documento.
4. Cita los requisitos (`CAM-6`) en las pruebas y en el PR, y las reglas de la constitución que toca el cambio.

`docs/FUNCTIONAL_SPECS.md` incluye funciones que no existen. Para saber qué hace la aplicación, mira el código y las pruebas.

## Comprobar

Cada línea, desde la raíz:

```bash
cd backend && python -m pytest -q
cd frontend-v2 && npm test -- --run && npm run build
cd frontend && npm test -- --run && npm run build
```

CI pasa además las pruebas de la API sobre PostgreSQL y construye las imágenes de Docker.
