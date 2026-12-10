# BACKUP_RESTORE_PLAN

## Local / desarrollo
- `scripts/01_backup.sh` — tar.gz del proyecto (sin dependencias ni `var/`) + SHA-256 verificado.
- Base de datos: `pg_dump -Fc yalinnette_beauty > yb-$(date +%F).dump`; restaurar con `pg_restore --clean --no-owner -d yalinnette_beauty yb-<fecha>.dump`.
- Respaldo previo a la migración V2.0 verificado con restauración de prueba (ver `PROJECT_AUDIT.md §1`).

## Producción (planificado, no creado)
| Activo | Mecanismo | Retención | RPO / RTO objetivo |
|---|---|---|---|
| RDS | Backups automáticos + PITR; snapshot manual antes de cada migración | 14 días (+ snapshots mensuales 12 meses) | RPO 5 min / RTO 1 h |
| S3 media | Versionado + reglas de ciclo de vida; replicación opcional | 90 días versiones previas | RPO ~0 / RTO 1 h |
| Secretos | Secrets Manager (versionado); copia offline cifrada de `FIELD_ENCRYPTION_KEY` custodiada por el propietario | — | **Sin esta clave los secretos TOTP no se pueden descifrar** |
| Imágenes | ECR, etiquetas inmutables por commit | 30 últimas | — |

## Prueba de restauración
Trimestral: restaurar el último snapshot en una instancia temporal, ejecutar `manage.py check` y contar órdenes/movimientos contra producción; documentar el resultado. El ledger de inventario y la auditoría son append-only: una restauración nunca debe editarse a mano.
