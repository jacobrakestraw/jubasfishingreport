import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "JubasFishingReport — NorCal river conditions",
  description: "Live flow, water temperature and weather for Northern California trout and salmon rivers.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
