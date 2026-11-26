import type { Metadata } from "next";
import { QueryProvider } from "@/providers/query-provider";
import "./globals.css";
export const metadata: Metadata = {
  title: {
    default: "FinScope — Financial intelligence, in focus",
    template: "%s · FinScope",
  },
  description:
    "Research public companies through source-linked SEC financial statements. Your financial research workspace.",
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" data-scroll-behavior="smooth">
      <body>
        <QueryProvider>{children}</QueryProvider>
      </body>
    </html>
  );
}
