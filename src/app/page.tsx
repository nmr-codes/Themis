"use client";

import React, { useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Briefcase,
  Building,
  Building2,
  FileCheck,
  FileText,
  HeartHandshake,
  Landmark,
  Menu,
  Receipt,
  Scale,
  ShieldAlert,
  ShieldCheck,
  Star,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { EditorialFooter } from "@/components/layout/footer";
import { LEGAL_CATEGORIES } from "@/lib/constants";
import { MOCK_SPECIALISTS } from "@/lib/mock-data";
import { cn, formatPrice } from "@/lib/utils";
import { toast } from "sonner";

const CATEGORY_ICONS: Record<string, React.ElementType> = {
  labor: Briefcase,
  family: HeartHandshake,
  civil: Scale,
  housing: Building,
  criminal: ShieldAlert,
  administrative: FileText,
  business: Building2,
  property: Landmark,
  contract: FileCheck,
  tax: Receipt,
};

const CATEGORY_STATUTES: Record<string, string> = {
  labor: "Mehnat Kodeksi",
  family: "Oila Kodeksi",
  civil: "Fuqarolik Kodeksi",
  housing: "Uy-joy Kodeksi",
  criminal: "Jinoyat va JPK",
  administrative: "MJtK va MSIK",
  business: "Tadbirkorlik kafolatlari qonuni",
  property: "Fuqarolik Kodeksi, III bo'lim",
  contract: "Fuqarolik Kodeksi, shartnomalar",
  tax: "Soliq Kodeksi",
};

const JusticeScalesCanvas = dynamic(
  () => import("@/components/3d/JusticeScalesCanvas"),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[360px] items-center justify-center text-[#D4AF37] md:min-h-[440px]">
        <Scale className="h-16 w-16 opacity-70" aria-hidden />
      </div>
    ),
  }
);

const NAV = [
  { href: "#namuna", label: "Tahlil namunasi" },
  { href: "#sohalar", label: "Sohalar" },
  { href: "#qanday-ishlaydi", label: "Qanday ishlaydi" },
  { href: "#advokatlar", label: "Advokatlar" },
  { href: "/about", label: "Loyiha haqida" },
];

// Illustrative sample of the AI triage output shown in the hero. Labelled as a sample in the UI.
const SAMPLES = [
  {
    tag: "Mehnat huquqi",
    situation:
      "Ish beruvchim 3 oydan beri maoshimni bermayapti va ishdan bo'shatish bilan tahdid qilmoqda.",
    article: "Mehnat Kodeksi, 161, 244, 333-moddalar",
    triage:
      "Ish haqini kechiktirish taqiqlangan; ish beruvchi har bir kechiktirilgan kun uchun kompensatsiya to'laydi. Mehnat shartnomasini bir tomonlama bekor qilish faqat qonunda ko'rsatilgan asoslar bilan mumkin.",
    steps: [
      "Ish beruvchiga yozma talabnoma yuborish va kirish raqamini olish",
      "Davlat mehnat inspeksiyasiga shikoyat kiritish",
      "Kechiktirilgan maosh va zarar bo'yicha sudga da'vo kiritish",
    ],
  },
  {
    tag: "Oila huquqi",
    situation: "Ajralishda aliment miqdori va bolaning ta'minoti qanday kafolatlanadi?",
    article: "Oila Kodeksi, 96, 99, 115-moddalar",
    triage:
      "Bir bola uchun daromadning to'rtdan bir qismi, ikki bola uchun uchdan bir qismi miqdorida aliment undiriladi. To'lashdan bosh tortilsa, sud buyrug'i Majburiy ijro byurosi orqali ijro etiladi.",
    steps: [
      "Tug'ilganlik guvohnomasi va FHDYO hujjatlarini tayyorlash",
      "Tuman sudiga sud buyrug'i uchun ariza topshirish",
      "Ijro hujjatini Majburiy ijro byurosiga berish",
    ],
  },
  {
    tag: "Uy-joy va ijara",
    situation: "Uy egasi 3 kun ichida uyni bo'shatishni va depozitni qaytarmasligini aytdi.",
    article: "Fuqarolik Kodeksi, 574, 600-moddalar",
    triage:
      "Shartnomada ko'rsatilgan muddatdan oldin bekor qilish uchun asos va yozma ogohlantirish talab etiladi. Depozitni asossiz ushlab qolish sud orqali talab qilinishi mumkin.",
    steps: [
      "Ijara shartnomasi va to'lov kvitansiyalarini yig'ish",
      "Depozitni qaytarish bo'yicha rasmiy talabnoma yuborish",
      "Zararni qoplash bo'yicha tuman sudiga da'vo tayyorlash",
    ],
  },
];

const PROMPTS = [
  "Ish beruvchi 2 oydan beri maosh bermayapti",
  "Nikohni bekor qilish va aliment undirish",
  "Ijara shartnomasini muddatidan oldin bekor qilish",
];

const STEPS = [
  {
    title: "Muammoni o'z so'zingiz bilan yozing",
    body: "Maxsus atamalar kerak emas. Tizim matnni 10 ta huquqiy sohadan biriga ajratadi.",
  },
  {
    title: "Tegishli qonun va qadamlarni ko'ring",
    body: "Javobda qonun moddalari va ketma-ket harakatlar ro'yxati beriladi. Bu dastlabki tahlil, yakuniy yuridik xulosa emas.",
  },
  {
    title: "Tasdiqlangan advokatni tanlang",
    body: "Soha, hudud, narx va reyting bo'yicha saralang, vaqt band qiling va onlayn suhbatlashing.",
  },
];

const DEMO_PERSONAS = {
  client: { id: "demo-client-1", email: "mijoz@themis.uz", full_name: "Dilshod Aliyev (Fuqaro)", role: "client" },
  specialist: { id: "spec-1", email: "azizbek.r@themis.uz", full_name: "Azizbek Rahimov (Advokat)", role: "specialist" },
  admin: { id: "demo-admin-1", email: "admin@themis.uz", full_name: "Nazoratchi Moderator (Admin)", role: "admin" },
} as const;

export default function LandingPage() {
  const router = useRouter();
  const [inquiryText, setInquiryText] = useState("");
  const [sample, setSample] = useState(0);
  const [menuOpen, setMenuOpen] = useState(false);
  const active = SAMPLES[sample];

  const submitInquiry = (e?: React.FormEvent, customQuery?: string) => {
    e?.preventDefault();
    const query = (customQuery ?? inquiryText).trim();
    if (!query) {
      toast.info("Avval huquqiy masalangizni yozing");
      return;
    }
    localStorage.setItem("themis_pending_inquiry", query);
    router.push(`/ai-chat?q=${encodeURIComponent(query)}`);
  };

  const demoSwitch = (role: keyof typeof DEMO_PERSONAS) => {
    const persona = DEMO_PERSONAS[role];
    localStorage.setItem("themis_demo_user", JSON.stringify(persona));
    toast.success(`${persona.full_name} sifatida kirdingiz`);
    router.push(role === "admin" ? "/admin" : role === "specialist" ? "/specialist" : "/dashboard");
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      <a
        href="#asosiy"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-md focus:bg-card focus:px-4 focus:py-2"
      >
        Asosiy mazmunga o&apos;tish
      </a>

      {/* Header */}
      <header className="sticky top-0 z-50 border-b bg-background/95 backdrop-blur-sm">
        <div className="container flex h-16 items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5" aria-label="Themis, bosh sahifa">
            <span className="flex h-9 w-9 items-center justify-center rounded-md bg-ink text-ink-foreground">
              <Scale className="h-[18px] w-[18px]" aria-hidden />
            </span>
            <span className="font-editorial-heading text-xl font-semibold leading-none">Themis</span>
          </Link>

          <nav aria-label="Asosiy" className="hidden items-center gap-1 lg:flex">
            {NAV.map((n) => (
              <Link
                key={n.href}
                href={n.href}
                className="rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
              >
                {n.label}
              </Link>
            ))}
          </nav>

          <div className="hidden items-center gap-2 lg:flex">
            <Button asChild variant="ghost">
              <Link href="/login">Kirish</Link>
            </Button>
            <Button asChild>
              <Link href="/ai-chat">AI tahlilni boshlash</Link>
            </Button>
          </div>

          <button
            type="button"
            className="flex h-11 w-11 items-center justify-center rounded-md hover:bg-secondary lg:hidden"
            aria-label={menuOpen ? "Menyuni yopish" : "Menyuni ochish"}
            aria-expanded={menuOpen}
            aria-controls="mobile-menu"
            onClick={() => setMenuOpen((v) => !v)}
          >
            {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        <div
          id="mobile-menu"
          hidden={!menuOpen}
          className="rise-in border-t bg-background lg:hidden"
        >
          <nav aria-label="Mobil" className="container flex flex-col py-3">
            {NAV.map((n) => (
              <Link
                key={n.href}
                href={n.href}
                onClick={() => setMenuOpen(false)}
                className="flex min-h-12 items-center border-b text-base font-medium"
              >
                {n.label}
              </Link>
            ))}
            <div className="flex gap-2 pt-4">
              <Button asChild variant="outline" className="flex-1" size="lg">
                <Link href="/login">Kirish</Link>
              </Button>
              <Button asChild className="flex-1" size="lg">
                <Link href="/ai-chat">AI tahlil</Link>
              </Button>
            </div>
          </nav>
        </div>
      </header>

      <main id="asosiy">
        {/* Hero */}
        <section className="relative overflow-hidden border-b border-white/10 bg-ink text-ink-foreground">
          <div className="pointer-events-none absolute inset-y-0 left-1/2 hidden w-px bg-white/10 lg:block" />
          <div className="container grid gap-10 py-12 sm:py-16 lg:min-h-[690px] lg:grid-cols-[1.05fr_.95fr] lg:items-center lg:gap-12 lg:py-20">
            <div className="rise-in">
              <p className="flex items-center gap-2 text-sm font-semibold text-[#D7B66B]">
                <span className="h-px w-8 bg-[#D7B66B]" />
                O&apos;zbekiston qonunchiligi bo&apos;yicha
              </p>
              <h1 className="font-editorial-heading mt-5 max-w-[13ch] text-[2.7rem] font-semibold leading-[1.02] sm:text-6xl lg:text-[4.25rem]">
                Huquqingizni bilish — adolat sari birinchi qadam
              </h1>
              <p className="mt-5 max-w-[48ch] text-base leading-relaxed text-ink-muted sm:text-lg">
                Muammoingizni oddiy tilda yozing. Tegishli huquqiy yo&apos;nalish va
                keyingi qadamlarni ko&apos;ring, zarur bo&apos;lsa advokat toping.
              </p>

              <form
                onSubmit={submitInquiry}
                className="mt-8 max-w-xl border border-white/15 bg-[#F7F4EE] p-4 text-foreground shadow-[4px_4px_0_rgba(0,0,0,0.18)] sm:p-5"
                aria-label="Huquqiy savol"
              >
                <label htmlFor="inquiry" className="mb-2 block text-sm font-semibold">
                  Huquqiy masalangizni yozing
                </label>
                <textarea
                  id="inquiry"
                  value={inquiryText}
                  onChange={(e) => setInquiryText(e.target.value)}
                  rows={3}
                  placeholder="Masalan: ish beruvchim maoshimni kechiktiryapti..."
                  className="w-full resize-none border border-input bg-card px-4 py-3 text-base leading-relaxed placeholder:text-muted-foreground/70 focus-visible:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/30"
                />
                <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <Button type="submit" size="lg" className="group">
                    Dastlabki tahlilni boshlash
                    <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
                  </Button>
                  <p className="text-xs text-muted-foreground">Ro&apos;yxatdan o&apos;tish shart emas</p>
                </div>
              </form>

              <div className="mt-5 flex max-w-xl flex-wrap gap-2" role="group" aria-label="Tayyor savollar">
                {PROMPTS.map((p) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => submitInquiry(undefined, p)}
                    className="min-h-10 border border-white/20 px-3 py-2 text-left text-xs text-ink-foreground transition-colors hover:border-[#D7B66B] hover:text-[#F1D99D] sm:text-sm"
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>

            <div className="rise-in relative mx-auto w-full max-w-[560px]" style={{ "--i": 2 } as React.CSSProperties}>
              <div className="absolute inset-4 border border-[#D7B66B]/20 sm:inset-8" aria-hidden />
              <div className="relative overflow-hidden border border-white/15 bg-[#101923]">
                <div className="absolute inset-x-0 top-0 z-10 flex items-center justify-between border-b border-white/10 px-4 py-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-ink-muted sm:px-6">
                  <span>Themis · Huquqiy yordam</span>
                  <span className="text-[#D7B66B]">Adolat mezoni</span>
                </div>
                <div className="pt-8">
                  <JusticeScalesCanvas className="min-h-[340px] md:min-h-[430px]" />
                </div>
                <div className="relative z-10 border-t border-white/10 bg-ink/90 px-5 py-4 sm:px-6">
                  <p className="text-xs font-semibold uppercase tracking-[0.12em] text-[#D7B66B]">
                    Konstitutsiya · 55-modda
                  </p>
                  <p className="mt-1 font-editorial-heading text-lg leading-snug text-ink-foreground">
                    Malakali yuridik yordam olish huquqi — har bir inson uchun.
                  </p>
                </div>
              </div>
              <p className="mt-4 text-center text-xs text-ink-muted">
                AI tahlili dastlabki ma&apos;lumot beradi, advokat maslahatining o&apos;rnini bosmaydi.
              </p>
            </div>
          </div>
        </section>

        {/* Process */}
        <section id="qanday-ishlaydi" className="border-b">
          <div className="container py-16 lg:py-20">
            <div className="grid gap-10 lg:grid-cols-[1fr_2fr] lg:gap-16">
              <div>
                <p className="eyebrow">Qanday ishlaydi</p>
                <h2 className="font-editorial-heading mt-3 text-3xl font-semibold leading-tight sm:text-4xl">
                  Savoldan advokatgacha uch qadam
                </h2>
              </div>
              <ol className="divide-y border-y">
                {STEPS.map((s, i) => (
                  <li key={s.title} className="grid grid-cols-[3rem_1fr] gap-4 py-6 sm:grid-cols-[4rem_1fr]">
                    <span className="font-editorial-heading text-4xl font-semibold leading-none text-primary sm:text-5xl">
                      {i + 1}
                    </span>
                    <div>
                      <h3 className="text-lg font-semibold">{s.title}</h3>
                      <p className="mt-1.5 max-w-[60ch] leading-relaxed text-muted-foreground">{s.body}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </section>

        {/* Sample analysis */}
        <section id="namuna" className="border-b bg-secondary/40">
          <div className="container grid gap-8 py-16 lg:grid-cols-[0.8fr_1.2fr] lg:items-start lg:gap-14 lg:py-20">
            <div className="lg:sticky lg:top-28">
              <p className="eyebrow">Tahlil namunasi</p>
              <h2 className="font-editorial-heading mt-3 text-3xl font-semibold leading-tight sm:text-4xl">
                Savol qanday qilib aniq qadamga aylanadi?
              </h2>
              <p className="mt-4 max-w-[48ch] leading-relaxed text-muted-foreground">
                Quyidagi javoblar tanish vaziyatlarga asoslangan namunalardir.
                Har bir ishning tafsilotlari va qo&apos;llanadigan qonunlar farq qilishi mumkin.
              </p>
            </div>

            <div className="overflow-hidden border border-border bg-card shadow-[3px_3px_0_hsl(var(--ink)/0.08)]">
              <div role="tablist" aria-label="Namunaviy holatlar" className="flex flex-wrap border-b bg-secondary/60">
                {SAMPLES.map((s, i) => (
                  <button
                    key={s.tag}
                    role="tab"
                    id={`sample-tab-${i}`}
                    aria-selected={sample === i}
                    aria-controls="sample-panel"
                    onClick={() => setSample(i)}
                    className={cn(
                      "relative min-h-12 flex-1 px-3 text-sm font-semibold transition-colors",
                      sample === i ? "bg-card text-foreground" : "text-muted-foreground hover:text-foreground"
                    )}
                  >
                    {s.tag}
                    {sample === i && <span className="absolute inset-x-0 top-0 h-0.5 bg-primary" />}
                  </button>
                ))}
              </div>

              <div
                id="sample-panel"
                role="tabpanel"
                aria-labelledby={`sample-tab-${sample}`}
                key={sample}
                className="rise-in p-5 sm:p-7"
              >
                <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Vaziyat</p>
                <p className="font-editorial-heading mt-2 text-xl leading-snug">{active.situation}</p>

                <hr className="my-5" />

                <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Tegishli norma</p>
                <p className="mt-2 inline-block border border-primary/25 bg-primary/5 px-2.5 py-1 text-sm font-medium text-primary">
                  {active.article}
                </p>
                <p className="mt-3 text-[0.9375rem] leading-relaxed">{active.triage}</p>

                <p className="mt-5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Keyingi qadamlar</p>
                <ol className="mt-3 space-y-3">
                  {active.steps.map((s, i) => (
                    <li key={s} className="flex gap-3 text-[0.9375rem] leading-snug">
                      <span className="font-editorial-heading w-5 shrink-0 text-lg font-semibold leading-none text-accent">
                        {i + 1}
                      </span>
                      {s}
                    </li>
                  ))}
                </ol>
              </div>
              <p className="border-t bg-secondary/40 px-5 py-3 text-xs text-muted-foreground sm:px-7">
                Namuna tariqasida keltirilgan. Aniq holat bo&apos;yicha advokat bilan maslahatlashing.
              </p>
            </div>
          </div>
        </section>

        {/* Categories */}
        <section id="sohalar" className="border-b bg-secondary/40">
          <div className="container py-16 lg:py-20">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
              <div>
                <p className="eyebrow">Huquqiy sohalar</p>
                <h2 className="font-editorial-heading mt-3 text-3xl font-semibold leading-tight sm:text-4xl">
                  10 ta yo&apos;nalish
                </h2>
              </div>
              <p className="max-w-[44ch] text-muted-foreground">
                Sohani tanlang va shu yo&apos;nalishdagi advokatlarni ko&apos;ring.
              </p>
            </div>

            <ul className="mt-10 grid border-t md:grid-cols-2 md:gap-x-12">
              {LEGAL_CATEGORIES.map((c) => {
                const Icon = CATEGORY_ICONS[c.id] ?? Scale;
                return (
                  <li key={c.id} className="border-b">
                    <Link
                      href={`/specialists?category=${c.id}`}
                      className="group flex items-center gap-4 py-4 transition-colors hover:text-primary"
                    >
                      <Icon
                        className="h-5 w-5 shrink-0 text-muted-foreground transition-colors group-hover:text-primary"
                        aria-hidden
                      />
                      <span className="min-w-0 flex-1">
                        <span className="block font-semibold">{c.name_uz}</span>
                        <span className="block truncate text-sm text-muted-foreground">
                          {CATEGORY_STATUTES[c.id]}
                        </span>
                      </span>
                      <ArrowRight
                        className="h-4 w-4 -translate-x-1 opacity-0 transition-all group-hover:translate-x-0 group-hover:opacity-100 group-focus-visible:translate-x-0 group-focus-visible:opacity-100"
                        aria-hidden
                      />
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        </section>

        {/* Advocates */}
        <section id="advokatlar" className="border-b">
          <div className="container py-16 lg:py-20">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
              <div>
                <p className="eyebrow">Advokatlar</p>
                <h2 className="font-editorial-heading mt-3 text-3xl font-semibold leading-tight sm:text-4xl">
                  Litsenziyasi tekshirilgan mutaxassislar
                </h2>
              </div>
              <Button asChild variant="outline">
                <Link href="/specialists">Barcha advokatlar</Link>
              </Button>
            </div>
            <p className="mt-4 max-w-[60ch] text-muted-foreground">
              Har bir advokatning diplomi va litsenziyasi platforma administratori tomonidan
              tekshiriladi. Quyida namunaviy profillar ko&apos;rsatilgan.
            </p>

            <ul className="mt-10 border-t">
              {MOCK_SPECIALISTS.map((s) => {
                const from = Math.min(...s.services.map((x) => x.price));
                return (
                  <li key={s.id} className="border-b">
                    <Link
                      href={`/specialists/${s.id}`}
                      className="group grid gap-x-8 gap-y-2 py-6 transition-colors hover:bg-secondary/50 sm:px-4 md:grid-cols-[1.4fr_1.6fr_auto] md:items-center"
                    >
                      <div>
                        <h3 className="font-editorial-heading text-xl font-semibold group-hover:text-primary">
                          {s.full_name}
                        </h3>
                        <p className="mt-1 flex items-center gap-1.5 text-sm text-success">
                          <ShieldCheck className="h-4 w-4" aria-hidden />
                          Litsenziya tasdiqlangan
                        </p>
                      </div>
                      <div className="text-sm text-muted-foreground">
                        <p>{s.categories.map((c) => c.name_uz).join(", ")}</p>
                        <p className="mt-1 flex flex-wrap items-center gap-x-3">
                          <span className="flex items-center gap-1 font-semibold text-foreground">
                            <Star className="h-3.5 w-3.5 fill-current text-warning" aria-hidden />
                            {s.rating_avg}
                            <span className="sr-only"> reyting</span>
                          </span>
                          <span>{s.rating_count} sharh</span>
                          <span>{s.experience_years} yil tajriba</span>
                        </p>
                      </div>
                      <p className="text-sm md:text-right">
                        <span className="text-muted-foreground">dan </span>
                        <span className="font-editorial-heading text-lg font-semibold">{formatPrice(from)}</span>
                      </p>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        </section>

        {/* For advocates */}
        <section className="bg-ink text-ink-foreground">
          <div className="container grid gap-8 py-14 md:grid-cols-[1.4fr_1fr] md:items-center lg:py-16">
            <div>
              <h2 className="font-editorial-heading text-3xl font-semibold leading-tight">
                Advokatmisiz? Mijozlar o&apos;zi murojaat qiladi
              </h2>
              <p className="mt-3 max-w-[56ch] leading-relaxed text-ink-muted">
                Profil, xizmat narxlari va ish jadvalini o&apos;zingiz boshqarasiz. Platforma
                komissiyasi 15%, daromad hisobi kabinetda ko&apos;rinadi.
              </p>
            </div>
            <div className="flex flex-wrap gap-3 md:justify-end">
              <Button asChild size="lg" className="bg-ink-foreground text-ink hover:bg-white">
                <Link href="/register">Profil yaratish</Link>
              </Button>
            </div>
          </div>
        </section>
      </main>

      {/* Demo mode */}
      <div className="border-t bg-secondary/60">
        <div className="container flex flex-col gap-3 py-4 text-sm sm:flex-row sm:items-center sm:justify-between">
          <p className="text-muted-foreground">Demo rejim: tizimni test ma&apos;lumotlari bilan ko&apos;rish</p>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onClick={() => demoSwitch("client")}>Fuqaro</Button>
            <Button size="sm" variant="outline" onClick={() => demoSwitch("specialist")}>Advokat</Button>
            <Button size="sm" variant="outline" onClick={() => demoSwitch("admin")}>Admin</Button>
          </div>
        </div>
      </div>

      <EditorialFooter />
    </div>
  );
}
