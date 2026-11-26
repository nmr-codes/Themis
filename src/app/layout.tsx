import type { Metadata, Viewport } from "next";
import { Onest, Source_Serif_4 } from "next/font/google";
import "./globals.css";
import { Toaster } from "sonner";

// Onest: UI face with Latin + Cyrillic. Source Serif 4: display face for headings and figures.
const sansFont = Onest({
  subsets: ["latin", "cyrillic"],
  variable: "--font-sans",
  display: "swap",
});

const serifFont = Source_Serif_4({
  subsets: ["latin", "cyrillic"],
  variable: "--font-serif",
  display: "swap",
  weight: ["400", "600", "700"],
});

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#F7F4EE" },
    { media: "(prefers-color-scheme: dark)", color: "#0B1020" },
  ],
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
};

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_APP_URL || "https://themis.uz"),
  title: {
    default: "Themis — Huquqiy Yordam | O'zbekiston yuridik platformasi",
    template: "%s | Themis — Huquqiy Yordam",
  },
  description:
    "O'zbekiston Respublikasi bo'yicha litsenziyalangan advokatlar reyestri, Lex.uz qonunchilik bazasiga asoslangan AI yuridik tahlili va xavfsiz onlayn huquqiy konsultatsiyalar platformasi.",
  keywords: [
    "Themis",
    "Huquqiy Yordam",
    "advokat",
    "yurist",
    "O'zbekiston yuridik platformasi",
    "advokatlar reyestri",
    "onlayn konsultatsiya",
    "AI huquqiy tahlil",
    "Lex.uz",
    "Adliya vazirligi",
    "Toshkent advokat",
  ],
  authors: [{ name: "Themis Legal Technologies" }],
  creator: "Themis Uzbekistan",
  icons: {
    icon: "/favicon.ico",
  },
  openGraph: {
    type: "website",
    locale: "uz_UZ",
    url: "https://themis.uz",
    siteName: "Themis — Huquqiy Yordam",
    title: "Themis — Huquqiy Yordam | O'zbekiston yuridik platformasi",
    description:
      "O'zbekiston Respublikasi bo'yicha litsenziyalangan advokatlar reyestri va AI yordamida tezkor yuridik tahlil.",
  },
  twitter: {
    card: "summary_large_image",
    title: "Themis — Huquqiy Yordam | O'zbekiston yuridik platformasi",
    description:
      "O'zbekiston Respublikasi bo'yicha litsenziyalangan advokatlar reyestri va AI yordamida tezkor yuridik tahlil.",
  },
  robots: {
    index: true,
    follow: true,
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="uz"
      className={`${serifFont.variable} ${sansFont.variable}`}
    >
      <body className="font-sans antialiased selection:bg-primary/20 bg-background text-foreground min-h-screen">
        {children}
        <Toaster
          position="top-right"
          richColors
          toastOptions={{
            style: {
              fontFamily: "var(--font-sans), system-ui, sans-serif",
              borderRadius: "0.5rem",
              border: "1px solid hsl(var(--border))",
            },
          }}
        />
      </body>
    </html>
  );
}
