export type CustomerRow = { id: string; first_name: string; last_name: string; email: string; phone_primary: string; phone_secondary: string;
  postal_address: Record<string, string> | null; created_at: string; status: string; email_verified: boolean; mfa_enabled: boolean;
  last_login: string | null; order_count: number; total_spent: string };
export const statusTone = { active: "success", blocked: "danger", inactive: "muted" } as const;
