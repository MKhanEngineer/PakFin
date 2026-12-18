import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PakFin — AI Financial Research",
  description: "Knowledge-grounded research for PSX, gold, and markets",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full">{children}</body>
    </html>
  );
}
