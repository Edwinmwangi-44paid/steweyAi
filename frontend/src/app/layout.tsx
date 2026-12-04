import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SteweyAI — Autonomous Customer Operations",
  description: "Enterprise Multi-Agent Fintech Operations & HITL Governance Platform",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="h-screen overflow-hidden bg-[#fafafa] text-zinc-950 font-sans antialiased selection:bg-indigo-100 selection:text-indigo-900">
        {children}
      </body>
    </html>
  );
}
