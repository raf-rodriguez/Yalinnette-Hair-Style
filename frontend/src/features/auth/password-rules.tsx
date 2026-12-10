import { Check, X } from "lucide-react";
import { z } from "zod";

export const passwordRules = [
  { test: (p: string) => p.length >= 12, label: "Al menos 12 caracteres" },
  { test: (p: string) => /[A-Z]/.test(p), label: "Una letra mayúscula" },
  { test: (p: string) => /[a-z]/.test(p), label: "Una letra minúscula" },
  { test: (p: string) => /\d/.test(p), label: "Un número" },
  { test: (p: string) => /[^A-Za-z0-9]/.test(p), label: "Un carácter especial" },
];

export const passwordSchema = z.string().max(256, "Usa un máximo de 256 caracteres.")
  .refine((p) => passwordRules.every((r) => r.test(p)), "La contraseña no cumple los requisitos.");

export function PasswordChecklist({ value }: { value: string }) {
  return (
    <ul className="mt-2 grid grid-cols-1 gap-1 text-xs sm:grid-cols-2" aria-label="Requisitos de la contraseña">
      {passwordRules.map((r) => {
        const ok = r.test(value);
        return (
          <li key={r.label} className={ok ? "flex items-center gap-1.5 text-success" : "flex items-center gap-1.5 text-muted"}>
            {ok ? <Check className="size-3.5" aria-hidden /> : <X className="size-3.5" aria-hidden />}
            {r.label}<span className="sr-only">{ok ? " (cumplido)" : " (pendiente)"}</span>
          </li>
        );
      })}
      <li className="text-muted sm:col-span-2">No se aceptan contraseñas comunes o filtradas. Puedes usar un manejador de contraseñas.</li>
    </ul>
  );
}
