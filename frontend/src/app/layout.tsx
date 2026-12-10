import type { Metadata, Viewport } from "next";

import { Toaster } from "@/components/ui/toaster";
import { ReauthDialog } from "@/features/account/reauth";
import { AskDialog } from "@/features/ui/ask";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Yalinnette Beauty — Your Beauty. Your Essence.", template: "%s · Yalinnette Beauty" },
  description: "Cuidado del cabello y la piel, cosméticos y accesorios de belleza de Yalinnette Beauty, Puerto Rico.",
  applicationName: "Yalinnette Beauty",
  metadataBase: new URL("https://yalinnettebeauty.com"),
  openGraph: { siteName: "Yalinnette Beauty", type: "website", locale: "es_PR" },
  robots: { index: true, follow: true },
};
export const viewport: Viewport = { themeColor: "#65483E", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es-PR">
      <body>
        {children}
        <Toaster />
        <AskDialog />
        <ReauthDialog />
      </body>
    </html>
  );
}
