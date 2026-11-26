"use client";

import Link from "next/link";
import { Scale } from "lucide-react";

const COLUMNS = [
  {
    title: "Platforma",
    links: [
      { href: "/ai-chat", label: "AI tahlil" },
      { href: "/specialists", label: "Advokatlar katalogi" },
      { href: "/#sohalar", label: "Huquqiy sohalar" },
      { href: "/#qanday-ishlaydi", label: "Qanday ishlaydi" },
    ],
  },
  {
    title: "Hujjatlar",
    links: [
      { href: "/about", label: "Loyiha haqida" },
      { href: "/privacy", label: "Maxfiylik siyosati" },
      { href: "/terms", label: "Foydalanish shartlari" },
    ],
  },
  {
    title: "Kabinetlar",
    links: [
      { href: "/login", label: "Kirish" },
      { href: "/register", label: "Ro'yxatdan o'tish" },
      { href: "/specialist", label: "Advokat kabineti" },
    ],
  },
];

export function EditorialFooter() {
  return (
    <footer className="bg-ink text-ink-foreground">
      <div className="container py-14">
        <div className="grid gap-10 md:grid-cols-[1.4fr_repeat(3,1fr)]">
          <div className="max-w-sm">
            <Link href="/" className="inline-flex items-center gap-2.5">
              <Scale className="h-5 w-5" aria-hidden />
              <span className="font-editorial-heading text-xl font-semibold">Themis</span>
            </Link>
            <p className="mt-4 text-sm leading-relaxed text-ink-muted">
              Huquqiy muammoni dastlabki tahlil qilish, tekshirilgan advokatni topish va
              onlayn konsultatsiya o&apos;tkazish uchun platforma.
            </p>
          </div>
          {COLUMNS.map((col) => (
            <nav key={col.title} aria-label={col.title}>
              <h2 className="text-sm font-semibold">{col.title}</h2>
              <ul className="mt-4 space-y-2.5 text-sm">
                {col.links.map((l) => (
                  <li key={l.href}>
                    <Link
                      href={l.href}
                      className="text-ink-muted transition-colors hover:text-ink-foreground"
                    >
                      {l.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </nav>
          ))}
        </div>
        <div className="mt-12 flex flex-col gap-2 border-t border-white/10 pt-6 text-xs text-ink-muted md:flex-row md:justify-between">
          <p>
            Themis AI javoblari dastlabki ma&apos;lumot hisoblanadi va advokat maslahatini
            almashtirmaydi.
          </p>
          <p>&copy; {new Date().getFullYear()} Themis</p>
        </div>
      </div>
    </footer>
  );
}
