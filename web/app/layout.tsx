import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FoxScan | Distance Verification",
  description: "Verify site-engineer travel distances against Google Maps.",
  icons: { icon: "/brand/icon-gold.svg" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
