// src/app/layout.tsx
// Kerangka utama HTML Bahasa Indonesia ("id") dengan kontainer mobile-first

import type { Metadata, Viewport } from "next";
import "./globals.css";
import { UI_COPY } from "@/lib/copy";
import { getSiteBaseUrl } from "@/lib/share-formatter";

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0F766E",
};

export function generateMetadata(): Metadata {
  const siteBase = getSiteBaseUrl();
  return {
    metadataBase: new URL(siteBase),
    title: {
      default: `${UI_COPY.brandName}: ${UI_COPY.brandSlogan}`,
      template: "%s",
    },
    description: `${UI_COPY.brandSlogan}. Rekomendasi jam terbaik olahraga, komuter motor, dan aktivitas keluarga berbasis prakiraan cuaca dan kualitas udara per jam di 9 kota Indonesia tanpa login.`,
    alternates: {
      canonical: "/",
    },
    openGraph: {
      type: "website",
      locale: "id_ID",
      siteName: UI_COPY.brandName,
      title: `${UI_COPY.brandName}: ${UI_COPY.brandSlogan}`,
      description: `${UI_COPY.brandSlogan}. Cek jadwal cuaca dan kualitas udara luar ruang tanpa login.`,
      url: siteBase,
      images: [
        {
          url: "/api/og?city=jakarta&activity=olahraga_lari&slot=home",
          width: 1200,
          height: 630,
          type: "image/png",
          alt: "Jadwal jam paling nyaman keluar rumah versi JamSejuk",
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: `${UI_COPY.brandName}: ${UI_COPY.brandSlogan}`,
      description: `${UI_COPY.brandSlogan}. Cek jadwal cuaca dan kualitas udara luar ruang tanpa login.`,
      images: ["/api/og?city=jakarta&activity=olahraga_lari&slot=home"],
    },
  };
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="id">
      <body className="min-h-screen bg-canvas font-sans text-ink-primary antialiased">
        <main className="mx-auto w-full max-w-md px-3.5 pb-10 pt-4 sm:px-4">
          {children}
        </main>
      </body>
    </html>
  );
}
