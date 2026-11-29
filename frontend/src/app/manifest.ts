import type { MetadataRoute } from "next";
import { appName } from "./brand";
export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/",
    name: appName + " · Football Ops",
    short_name: appName,
    lang: "th",
    start_url: "/",
    scope: "/",
    display: "standalone",
    background_color: "#ffffff",
    theme_color: "#345BFA",
    icons: [
      { src: "/icons/pitch-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icons/pitch-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icons/pitch-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
