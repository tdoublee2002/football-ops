import type { Metadata, Viewport } from "next";
import { seedEnglish, seedThai } from "./fonts";
import { appName } from "./brand";
import "./globals.css";
import "./matchday.css";

export const metadata: Metadata = {
  title: `Matchday · ${appName}`,
  icons: { apple: "/icons/pitch-192.png" },
  description: "นัดเตะบอลประจำสัปดาห์",
};

export const viewport: Viewport = {
  viewportFit: "cover",
  interactiveWidget: "resizes-content",
  themeColor: "#345bfa",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="th" className={`${seedThai.variable} ${seedEnglish.variable}`}>
      <body>{children}</body>
    </html>
  );
}
