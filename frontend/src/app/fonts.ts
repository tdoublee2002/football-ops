import localFont from "next/font/local";

export const seedThai = localFont({
  src: [
    { path: "./fonts/LINESeedSansTH_W_Rg.woff2", weight: "400", style: "normal" },
    { path: "./fonts/LINESeedSansTH_W_Bd.woff2", weight: "700", style: "normal" },
  ],
  variable: "--font-seed-th",
  adjustFontFallback: false,
  // The Thai files also contain Latin glyphs. Route only Thai code points here.
  declarations: [{ prop: "unicode-range", value: "U+0E00-0E7F" }],
});

export const seedEnglish = localFont({
  src: [
    { path: "./fonts/LINESeedSans_W_Rg.woff2", weight: "400", style: "normal" },
    { path: "./fonts/LINESeedSans_W_Bd.woff2", weight: "700", style: "normal" },
  ],
  variable: "--font-seed-en",
  adjustFontFallback: false,
});
