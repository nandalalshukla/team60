import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Uni Pal | Student support",
  description: "Find support for student wellbeing, academics, health, finances, and accommodation.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
