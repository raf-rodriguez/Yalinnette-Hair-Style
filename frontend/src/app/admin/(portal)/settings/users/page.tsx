"use client";
import { Plus } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select } from "@/components/ui/input";
import { Alert, Badge, PageHeader, Skeleton } from "@/components/ui/misc";
import { Table, Td, Th } from "@/components/ui/table";
import { withReauth } from "@/features/account/reauth";
import { ask } from "@/features/ui/ask";
import { api, ApiError } from "@/lib/api";
import { dateTime } from "@/lib/utils";
import { useSession } from "@/stores/session";
import { toast } from "@/stores/ui";

type AdminUser = { id: string; first_name: string; last_name: string; email: string; role: string; is_active: boolean; mfa_enabled: boolean; last_login: string | null; created_at: string };

export default function AdminUsers() {
  const me = useSession((s) => s.user);
  const [rows, setRows] = useState<AdminUser[] | null>(null);
  const [invite, setInvite] = useState<{ first_name: string; last_name: string; email: string; role: string } | null>(null);
  const load = useCallback(() => api<AdminUser[]>("/admin/users/").then(setRows).catch(() => setRows([])), []);
  useEffect(() => { load(); }, [load]);
  if (me && me.role !== "SUPER_ADMIN") return <Alert tone="danger">Solo los super administradores pueden manejar usuarios administrativos.</Alert>;
  async function patch(u: AdminUser, body: Record<string, unknown>) {
    try { await withReauth(() => api(`/admin/users/${u.id}/`, { method: "PATCH", body })); toast.success("Actualizado."); load(); }
    catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo completar."); }
  }
  return (
    <>
      <PageHeader title="Usuarios administradores" description="Invita administradores por correo. Cada persona crea su contraseña y debe activar MFA." actions={<Button onClick={() => setInvite({ first_name: "", last_name: "", email: "", role: "ADMIN" })}><Plus /> Invitar</Button>} />
      {!rows ? <Skeleton className="h-48" /> : (
        <Table>
          <thead><tr><Th>Nombre</Th><Th>Correo electrónico</Th><Th>Rol</Th><Th>MFA</Th><Th>Estado</Th><Th>Último acceso</Th><Th /></tr></thead>
          <tbody>{rows.map((u) => {
            const self = u.id === me?.id;
            return (
              <tr key={u.id}><Td className="font-medium">{u.first_name} {u.last_name}{self && <Badge className="ml-2">Tú</Badge>}</Td><Td>{u.email}</Td>
                <Td><Select aria-label={`Rol de ${u.email}`} className="h-8 w-40" disabled={self} value={u.role} onChange={(e) => patch(u, { role: e.target.value })}><option value="ADMIN">Admin</option><option value="SUPER_ADMIN">Super admin</option></Select></Td>
                <Td>{u.mfa_enabled ? <Badge tone="success">Activado</Badge> : <Badge tone="warning">Pendiente</Badge>}</Td>
                <Td>{u.is_active ? <Badge tone="success">Activa</Badge> : <Badge tone="muted">Desactivado</Badge>}</Td><Td className="text-xs">{dateTime(u.last_login)}</Td>
                <Td>{!self && <Button variant="ghost" size="sm" onClick={async () => { if ((await ask({ title: u.is_active ? "Desactivar usuario" : "Activar usuario", message: `¿${u.is_active ? "Desactivar" : "Activar"} la cuenta ${u.email}?`, confirmLabel: u.is_active ? "Desactivar" : "Activar", danger: u.is_active })) !== null) patch(u, { is_active: !u.is_active }); }}>{u.is_active ? "Desactivar" : "Activar"}</Button>}</Td></tr>
            );
          })}</tbody>
        </Table>
      )}
      <Dialog open={!!invite} onOpenChange={(o) => !o && setInvite(null)} title="Invitar administrador">
        {invite && (
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={async (e) => { e.preventDefault(); try { await withReauth(() => api("/admin/users/", { method: "POST", body: invite })); toast.success("Invitación enviada."); setInvite(null); load(); } catch (e2) { toast.error(e2 instanceof ApiError ? (Object.values(e2.fields)[0]?.[0] ?? e2.message) : "No se pudo completar."); } }}>
            <Field label="Nombre" htmlFor="if"><Input id="if" required value={invite.first_name} onChange={(e) => setInvite({ ...invite, first_name: e.target.value })} /></Field>
            <Field label="Apellido" htmlFor="il"><Input id="il" required value={invite.last_name} onChange={(e) => setInvite({ ...invite, last_name: e.target.value })} /></Field>
            <Field label="Correo electrónico" htmlFor="ie"><Input id="ie" type="email" required value={invite.email} onChange={(e) => setInvite({ ...invite, email: e.target.value })} /></Field>
            <Field label="Rol" htmlFor="ir"><Select id="ir" value={invite.role} onChange={(e) => setInvite({ ...invite, role: e.target.value })}><option value="ADMIN">Admin</option><option value="SUPER_ADMIN">Super admin</option></Select></Field>
            <div className="flex justify-end sm:col-span-2"><Button type="submit">Enviar invitación</Button></div>
          </form>
        )}
      </Dialog>
    </>
  );
}
