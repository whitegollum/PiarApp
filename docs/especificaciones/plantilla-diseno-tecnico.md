# <Función>: diseño técnico

> **Fecha:** AAAA-MM-DD · **Estado:** borrador · **Requisitos:** [<función>-requisitos.md](<función>-requisitos.md) (`XXX-1` a `XXX-n`)

<!-- Borra los comentarios y las secciones que no apliquen. -->

## Resumen

<!-- La solución en cuatro o cinco líneas, para aprobarla sin leer el resto. -->

## Piezas

| Pieza | Dónde | Qué hace |
|---|---|---|

<!-- Rutas reales del repositorio. Marca lo nuevo con «(nuevo)». -->

## Base de datos

<!-- Tablas y campos, migración, y si los datos entran en la copia de seguridad (data_transfer.py). -->

## API

| Ruta | Quién puede | Devuelve |
|---|---|---|

<!-- Incluye los errores: 401 sin sesión, 403 si no pertenece al club, 404 si el elemento es de otro club. -->

## Pantallas

<!-- Qué frontal cambia. Estados: cargando, error, vacío y contenido. -->

## Configuración

| Variable | Dónde | Valor inicial |
|---|---|---|

## Constitución

<!-- Solo las reglas que condicionan este diseño y las que no cumple. Lo que no se cumple exige una excepción
     aprobada, con motivo y fecha de revisión, en PLAN_CONSTITUCION.md. -->

| Regla | Cómo se cumple, o qué excepción se pide |
|---|---|

## Qué se ha probado

<!-- Prototipos y medidas, con su resultado. Di también qué falta por probar. -->

## Orden de construcción

Cada paso es una rama y un PR, con sus pruebas:

| Paso | Qué se entrega | Cubre | Estado |
|---|---|---|---|
| 1 | <…> | `XXX-1`, `XXX-2` | Pendiente |

<!-- Todos los requisitos P1 aparecen en «Cubre». Los que se dejan para después se dicen aquí. -->

**Para volver atrás:** <cómo se desactiva o se deshace, y qué no se puede deshacer>.

## Lo que hace falta de otras personas

- <Accesos, datos o cambios fuera del repositorio>
