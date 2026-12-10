# MFA_FIDO2_REPORT

| Método | Implementación | Verificación |
|---|---|---|
| TOTP (RFC 6238) | `pyotp`; secreto cifrado con Fernet (`FIELD_ENCRYPTION_KEY`); ventana ±1; anti-replay por `last_used_step`; QR SVG generado en servidor | pytest (`test_totp_enrolment_and_recovery_codes`, `test_totp_login_step_and_replay_protection`, `test_totp_secret_encrypted_at_rest`) + **manual en navegador**: enrolamiento real de un SUPER_ADMIN de prueba el 2026-12-08 |
| Códigos de recuperación | 10 códigos, hash Argon2, un solo uso, regeneración con re-auth | pytest |
| WebAuthn / FIDO2 / passkeys | `py_webauthn` 3.0.1; RP ID y orígenes configurados; desafíos de un solo uso con TTL 5 min; user handle opaco; `excludeCredentials`; login sin contraseña (passkey) y como segundo factor | pytest con credenciales simuladas (`test_registration_options_bind_rp_and_exclude_existing`, `test_challenge_is_single_use_and_bad_credential_rejected`, `test_authentication_challenge_expires`). **Pendiente: prueba con autenticador físico** (YubiKey / Touch ID / Windows Hello) |

## Políticas
- ADMIN y SUPER_ADMIN: MFA obligatoria. Sin MFA, la API responde 403 `mfa_enrollment_required` y el portal solo permite la página de Seguridad (verificado por E2E).
- Un administrador no puede eliminar su último método MFA (`test_admin_cannot_remove_last_mfa_method`).
- Activar/desactivar MFA, regenerar códigos y eliminar llaves requieren re-autenticación reciente y envían alerta por correo.
- El reset de contraseña no desactiva MFA (`test_reset_does_not_disable_mfa`).

## Producción
`WEBAUTHN_RP_ID=yalinnettebeauty.com` y `WEBAUTHN_ORIGINS=https://yalinnettebeauty.com` (y el subdominio admin si se separa).
