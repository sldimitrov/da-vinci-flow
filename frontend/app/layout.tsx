import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "Da Vinci Flow",
    template: "%s · Da Vinci Flow",
  },
  description: "Internal administration for training courses",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="bg" className="h-full antialiased">
      <body className="min-h-full">{children}</body>
    </html>
  );
}
