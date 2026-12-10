export const metadata = { title: "Política de Privacidad" };
export default function Page() {
  return (<>
    <h1>Política de Privacidad</h1>
    <p>Recopilamos la información necesaria para manejar tu cuenta y completar tus órdenes: nombre, correo, teléfono, direcciones e historial de órdenes.</p>
    <h2>Pagos</h2><p>Stripe procesa los datos de las tarjetas. Yalinnette Beauty nunca guarda números completos ni códigos de seguridad; solo conservamos la marca, los últimos cuatro dígitos y la fecha de vencimiento para mostrarlos.</p>
    <h2>Seguridad</h2><p>Las contraseñas se guardan cifradas con Argon2id. Las sesiones usan cookies seguras HttpOnly. Los administradores deben usar autenticación de múltiples factores.</p>
    <h2>Tus opciones</h2><p>Puedes actualizar tu perfil en cualquier momento y pedir el cierre de tu cuenta desde la página de Contacto.</p>
  </>);
}
