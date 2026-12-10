export type Role = "CUSTOMER" | "ADMIN" | "SUPER_ADMIN";
export type Me = {
  id: string; email: string; first_name: string; last_name: string; role: Role;
  email_verified: boolean; mfa_enabled: boolean; avatar_url: string | null; created_at: string;
  mfa_enrollment_required?: boolean;
};
export type Availability = "in_stock" | "low_stock" | "out_of_stock" | "unavailable";
export type ProductCard = {
  id: string; slug: string; sku: string; name: string; brand: string; category: string; category_slug: string;
  price: string; image_url: string | null; availability: Availability; available_quantity: number;
};
export type ProductImage = { id: number; url: string; alt_text: string; position: number; is_primary: boolean };
export type ProductDetail = ProductCard & { description: string; images: ProductImage[]; related: ProductCard[] };
export type Category = { id: number; name: string; slug: string; description: string; image_url: string | null; product_count: number | null };
export type CartSummary = {
  delivery_method: string; subtotal: string; discount_total: string; shipping_total: string; tax_total: string;
  tax_rate_percent: string; total: string; problems: string[];
};
export type CartItem = { id: number; product: ProductCard; quantity: number; unit_price: string; line_subtotal: string; problem: string | null };
export type Cart = { items: CartItem[]; item_count: number; summary: CartSummary };
export type OrderItem = {
  id: number; product_name: string; sku: string; brand: string; category_name: string; unit_price: string;
  quantity: number; line_subtotal: string; line_tax: string; product_slug: string; unit_cost?: string;
};
export type OrderListItem = {
  id: string; number: string; created_at: string; paid_at: string | null; total: string; payment_status: string;
  fulfillment_status: string; display_status: string; delivery_method: string; item_count: number;
  customer_name?: string; customer_email?: string; requires_attention?: boolean;
};
export type OrderDetail = OrderListItem & {
  items: OrderItem[]; subtotal: string; discount_total: string; shipping_total: string; tax_total: string; tax_rate_percent: string;
  refunded_total: string; shipping_address: Record<string, string>; tracking_number: string; customer_name: string; customer_email: string;
  history: { field: string; from_value: string; to_value: string; note: string; actor: string | null; created_at: string }[];
  payment: { status: string; card_brand: string; card_last4: string; succeeded_at: string | null; failure_message: string } | null;
};
export type Address = {
  id: number; kind: "postal" | "physical" | "shipping"; label: string; recipient_name: string; line1: string; line2: string;
  urbanization: string; city: string; state: string; postal_code: string; country: string; phone: string; is_default: boolean;
};
