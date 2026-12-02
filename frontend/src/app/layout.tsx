import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SteweyAI | Autonomous Customer Operations",
  description: "Multi-Agent Fintech Customer Operations & HITL Supervisor Platform",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#090d16] text-slate-100 antialiased">
        {children}
      </body>
    </html>
  );
}
