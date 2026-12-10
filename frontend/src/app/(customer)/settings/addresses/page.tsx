import { redirect } from "next/navigation";

// Addresses now live on the profile page.
export default function Page() {
  redirect("/profile#addresses");
}
