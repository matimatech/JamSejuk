// src/app/robots.ts
// Mengizinkan Googlebot dan bot pratinjau WhatsApp/Telegram/X mengindeks halaman kota & /api/og

import type { MetadataRoute } from "next";
import { getSiteBaseUrl } from "@/lib/share-formatter";

export default function robots(): MetadataRoute.Robots {
  const siteBase = getSiteBaseUrl();
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/", "/kota/", "/api/og"],
        disallow: ["/api/v1/internal/"],
      },
    ],
    sitemap: `${siteBase}/sitemap.xml`,
  };
}
