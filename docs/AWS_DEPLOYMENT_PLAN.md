# AWS_DEPLOYMENT_PLAN — Yalinnette Beauty (cuenta independiente de XTEPHIX)

> **Plan, no ejecución.** No se ha creado ningún recurso AWS ni se ha tocado infraestructura existente. Toda creación requiere autorización expresa del propietario.

## Principios
- **Cuenta AWS nueva y dedicada** (AWS Organizations o cuenta independiente) — sin compartir VPC, RDS, buckets, IAM, secretos, dominios ni pipelines de XTEPHIX.
- Región: `us-east-1` (latencia baja desde Puerto Rico).
- Infraestructura como código (Terraform o CDK) revisada antes de aplicar; despliegue manual tras aprobación en GitHub (`release-gate`).

## Arquitectura objetivo
| Capa | Servicio | Notas |
|---|---|---|
| DNS / TLS | Route 53 + ACM | `yalinnettebeauty.com` (provisional; dominio aún no adquirido) |
| Borde | CloudFront + AWS WAF (reglas gestionadas + rate limiting) | Opcional en fase 1 |
| Cómputo | ECS Fargate (2 servicios: frontend Next.js, backend gunicorn) detrás de un ALB | Imágenes en ECR; tareas en subredes privadas |
| Base de datos | RDS PostgreSQL 17 (db.t4g.micro/small), cifrado KMS, backups automáticos 7–14 días, Multi-AZ opcional | Sin acceso público |
| Media | S3 privado (SSE, Block Public Access, URLs firmadas) | `AWS_STORAGE_BUCKET_NAME` |
| Correo | Amazon SES (dominio verificado, DKIM/SPF/DMARC, salir del sandbox) | Credenciales SMTP en Secrets Manager |
| Secretos | AWS Secrets Manager → variables de entorno de la tarea | `DJANGO_SECRET_KEY`, `FIELD_ENCRYPTION_KEY`, Stripe, SMTP, DB |
| Tareas programadas | EventBridge Scheduler → tarea ECS `manage.py expire_reservations` cada 5 min | |
| Observabilidad | CloudWatch Logs/Alarms, ALB health check `/api/health/` | |
| IAM | Roles de tarea con mínimo privilegio; GitHub OIDC para push a ECR | Sin claves de larga duración |

## Pasos (cada uno requiere autorización)
1. Crear la cuenta AWS dedicada, MFA en root, presupuesto y alertas de facturación.
2. Adquirir/verificar dominio; zona en Route 53; certificado ACM.
3. Aplicar IaC: VPC, subredes, RDS, S3, ECR, ECS, ALB, Secrets Manager.
4. Verificar dominio en SES y solicitar salida del sandbox.
5. Configurar Stripe **modo prueba** contra el entorno *staging*; validar flujo completo.
6. Pentest/revisión externa; validación legal (términos, privacidad, IVU).
7. Autorización del propietario para claves live (`STRIPE_ALLOW_LIVE_MODE=true`) y salida a producción.
8. `migrate`, `createcachetable`, `create_superadmin` en una tarea única; enrolar MFA del super admin.

## Rollback
Imágenes etiquetadas por commit en ECR → volver a la revisión anterior de la task definition. Base de datos: snapshot previo a cada migración (ver `BACKUP_RESTORE_PLAN.md`).
