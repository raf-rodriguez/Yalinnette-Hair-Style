import { redirect } from "next/navigation";

/** Categories now live inside Inventario; old links keep working. */
export default function CategoriesPage() {
  redirect("/admin/inventory?tab=categories");
}
