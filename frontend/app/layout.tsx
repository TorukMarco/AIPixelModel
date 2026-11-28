import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "AIPixelModel",
  description: "Genera pixel art con tu IA y descárgalo como PNG.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="es">
      <body>{children}</body>
    </html>
  );
}
