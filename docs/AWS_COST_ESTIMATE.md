# AWS_COST_ESTIMATE

> **Estimación orientativa, no cotización.** Cifras aproximadas en USD/mes basadas en precios públicos on-demand de `us-east-1` conocidos a mediados de 2026; **deben confirmarse en AWS Pricing Calculator** antes de autorizar. No se ha creado ningún recurso.

| Componente | Configuración mínima | Aprox. USD/mes |
|---|---|---|
| ECS Fargate | 2 tareas (0.25–0.5 vCPU, 0.5–1 GB) 24/7 | 20 – 40 |
| Application Load Balancer | 1 ALB, tráfico bajo | 18 – 25 |
| RDS PostgreSQL | db.t4g.micro, 20 GB gp3, Single-AZ | 15 – 25 (Multi-AZ ≈ ×2) |
| NAT Gateway | 1 (salida a Stripe/SES/HIBP) | 33 – 45 (o VPC endpoints + subredes públicas para reducir) |
| S3 + CloudFront | < 10 GB, tráfico bajo | 1 – 10 |
| Secrets Manager | ~6 secretos | 2 – 4 |
| SES | < 10.000 correos | ≈ 1 |
| CloudWatch | logs y alarmas básicas | 5 – 15 |
| Route 53 | 1 zona + dominio (anual aparte) | ≈ 1 |
| WAF (opcional) | ACL + reglas gestionadas | 10 – 20 |
| **Total aproximado** | | **≈ 95 – 185 / mes** |

No incluye: comisiones de Stripe (por transacción), registro del dominio, soporte AWS, ni pentest.

Alternativa de menor costo para el arranque: Lightsail/una instancia EC2 con Docker Compose + RDS micro (≈ 30–60 USD/mes), aceptando menor disponibilidad.
