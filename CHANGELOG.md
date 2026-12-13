# Changelog

## 2.2.0

### Añadido
- Cantidad inicial al crear un producto.
- Movimiento "Venta en persona".

### Cambiado
- Admin: perfil, configuración, seguridad y usuarios pasan al menú de la cuenta (arriba); Auditoría queda bajo Solicitudes; Cerrar sesión está solo en ese menú.
- Inventario permite crear, editar y eliminar productos y categorías (Categorías ya no está en el menú).
- La página Productos queda para publicar, bloquear, archivar y restaurar; crear y editar se hace en Inventario.
- "Crear" producto pide la foto en el mismo formulario y lo publica en la tienda (ya no queda en borrador).
- Tarjetas de producto de la tienda con estilo holográfico y diseño plano dividido.

## 2.1.1

### Corregido
- Iniciar sesión de nuevo sobre una sesión abierta (cuenta con MFA) ya no falla con "El intento de acceso venció".
- Menú lateral: no alarga la página y cabe completo en ventanas bajas.
- Estados en español en Inventario y Clientas; encabezados de la tabla de órdenes.
- Orden alfabético con acentos igual en cualquier servidor.
- Versión válida del escáner de imágenes en la automatización de GitHub.
- Un reembolso completo anota la cancelación de la entrega en el historial; los detalles de la orden ya no se recortan en pantallas angostas.

### Cambiado
- Categorías y productos de ejemplo en español.

## [2.1.0] — 2026-12-09
### Cambiado
- Toda la aplicación (tienda, administración, correos, recibos, reportes y mensajes del servidor) está en español de Puerto Rico (`es-PR`). Los documentos técnicos de `docs/` y las llaves de la API no cambian.
- Los avisos `confirm`/`prompt` del navegador se reemplazaron por paneles laterales propios (eliminar, bloquear, archivar, cancelar, desactivar).

## [2.0.0] — 2026-12-08 (no publicado; desarrollo local)
### Añadido
- Plataforma de e-commerce **Yalinnette Beauty** con portales de clientas y administración.
- Backend Django 5.2 LTS modular (accounts, security, audit, notifications, commerce, catalog, inventory, cart, orders, payments, product_requests, expenses, reports) sobre PostgreSQL.
- Autenticación por sesión HttpOnly + CSRF, Argon2id, verificación de email, RBAC (CUSTOMER/ADMIN/SUPER_ADMIN), MFA obligatoria para administración (TOTP, WebAuthn/passkeys, códigos de recuperación), re-autenticación para acciones sensibles, sesiones revocables.
- Stripe Payment Element, tarjetas guardadas, webhook idempotente, reembolsos parciales/totales con reingreso.
- Inventario con ledger inmutable, reservas con TTL y protección contra sobreventa.
- Solicitudes de productos agotados, gastos, 19 reportes con PDF/XLSX, auditoría append-only.
- Frontend Next.js 16 / TypeScript estricto con sidebar colapsable, breadcrumbs, paleta de marca y WCAG 2.2 AA en páginas públicas.
- Dockerfiles, docker-compose de desarrollo, GitHub Actions CI (sin despliegue automático), scripts por etapa, documentación y evidencia.
### Eliminado
- Sistema de citas, WhatsApp/Twilio, ATH Móvil, PayPal, endpoint público de seed, confirmación manual de pago, SQLite, marca "Hair & Style". Ver `docs/REMOVAL_REPORT.md`.
### Corregido
- 19 vulnerabilidades de la auditoría (V-01…V-19).
- Fechas de negocio calculadas en UTC en lugar de America/Puerto_Rico entre 20:00 y 23:59 AST.
