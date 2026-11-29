import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/components/auth-provider";
import { Toaster } from "@/components/ui/sonner";

export const metadata: Metadata = {
  title: "AEGIS AI",
  description: "Verified employee intelligence with role-aware access",
  icons: {
    icon: "/aegis-logo-mark-v1.png",
    shortcut: "/aegis-logo-mark-v1.png",
    apple: "/aegis-logo-mark-v1.png",
  },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className="h-full font-sans antialiased"
    >
      <body className="min-h-full flex flex-col"><AuthProvider>{children}</AuthProvider><Toaster position="top-right" richColors /></body>
    </html>
  );
}
