import type { Metadata } from "next";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  FileText,
  Scale,
  ShieldCheck,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { EditorialFooter } from "@/components/layout/footer";

const JusticeScalesCanvas = dynamic(
  () => import("@/components/3d/JusticeScalesCanvas"),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[300px] items-center justify-center text-[#D4AF37] md:min-h-[380px]">
        <Scale className="h-14 w-14 opacity-70" aria-hidden />
      </div>
    ),
  }
);

export const metadata: Metadata = {
  title: "Themis haqida",
  description:
    "Themis huquqiy masalani tushunish, dastlabki yo'nalish olish va advokat topishga yordam beruvchi platforma.",
};

const PILLARS = [
  {
    number: "01",
    icon: FileText,
    title: "Vaziyatni tushunish",
    body: "Masalangizni o'z so'zingiz bilan bayon qiling. Dastlabki tahlil muhim savollar va ehtimoliy huquqiy yo'nalishni ko'rsatadi.",
  },
  {
    number: "02",
    icon: BookOpen,
    title: "Qonuniy asosni ko'rish",
    body: "Tahlil tegishli huquqiy manbalar va keyingi amaliy qadamlar haqida yo'l-yo'riq beradi.",
  },
  {
    number: "03",
    icon: ShieldCheck,
    title: "Mutaxassis bilan bog'lanish",
    body: "Advokatlar katalogidan yo'nalishingizga mos mutaxassisni topib, konsultatsiya uchun murojaat qiling.",
  },
];

export default function AboutPage() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="sticky top-0 z-50 border-b bg-background/95 backdrop-blur-sm">
        <div className="container flex h-16 items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5" aria-label="Themis, bosh sahifa">
            <span className="flex h-9 w-9 items-center justify-center rounded-md bg-ink text-ink-foreground">
              <Scale className="h-[18px] w-[18px]" aria-hidden />
            </span>
            <span className="font-editorial-heading text-xl font-semibold leading-none">Themis</span>
          </Link>

          <nav aria-label="Asosiy" className="hidden items-center gap-1 sm:flex">
            <Link href="/#sohalar" className="rounded-md px-3 py-2 text-sm text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground">
              Huquqiy sohalar
            </Link>
            <Link href="/specialists" className="rounded-md px-3 py-2 text-sm text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground">
              Advokatlar
            </Link>
          </nav>

          <Button asChild size="sm">
            <Link href="/ai-chat">
              Tahlilni boshlash
              <ArrowRight className="ml-2 h-4 w-4" aria-hidden />
            </Link>
          </Button>
        </div>
      </header>

      <main>
        <section className="overflow-hidden border-b border-white/10 bg-ink text-ink-foreground">
          <div className="container grid gap-8 py-12 sm:py-16 lg:min-h-[560px] lg:grid-cols-[1.05fr_.95fr] lg:items-center lg:gap-12 lg:py-16">
            <div>
              <p className="flex items-center gap-2 text-sm font-semibold text-[#D7B66B]">
                <span className="h-px w-8 bg-[#D7B66B]" />
                Themis · Huquqiy yordam
              </p>
              <h1 className="font-editorial-heading mt-5 max-w-[13ch] text-4xl font-semibold leading-[1.04] sm:text-5xl lg:text-6xl">
                Qonun tilini tushunarli qadamga aylantiramiz
              </h1>
              <p className="mt-5 max-w-[54ch] text-base leading-relaxed text-ink-muted sm:text-lg">
                Themis huquqiy masalangizni tartibga solish, dastlabki ma&apos;lumot
                olish va kerak bo&apos;lsa advokat bilan bog&apos;lanish uchun yaratilgan.
              </p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Button asChild size="lg">
                  <Link href="/ai-chat">
                    Masalamni yozaman
                    <ArrowRight className="ml-2 h-4 w-4" aria-hidden />
                  </Link>
                </Button>
                <Button asChild size="lg" variant="outline" className="border-white/30 bg-transparent text-ink-foreground hover:bg-white/10 hover:text-ink-foreground">
                  <Link href="/specialists">Advokatlarni ko&apos;rish</Link>
                </Button>
              </div>
              <p className="mt-5 max-w-[54ch] text-xs leading-relaxed text-ink-muted">
                AI tahlili dastlabki yo&apos;l-yo&apos;riq beradi. U individual advokat
                maslahati yoki rasmiy huquqiy xulosaning o&apos;rnini bosmaydi.
              </p>
            </div>

            <div className="relative mx-auto w-full max-w-[500px] border border-white/15 bg-[#101923]">
              <div className="flex items-center justify-between border-b border-white/10 px-4 py-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-ink-muted sm:px-5">
                <span>Huquqiy yordam</span>
                <span className="text-[#D7B66B]">Adolat mezoni</span>
              </div>
              <JusticeScalesCanvas className="min-h-[300px] md:min-h-[380px]" />
              <p className="border-t border-white/10 px-4 py-3 font-editorial-heading text-lg text-ink-foreground sm:px-5">
                Kuch adolatdadir
              </p>
            </div>
          </div>
        </section>

        <section className="border-b">
          <div className="container grid gap-8 py-14 sm:py-16 lg:grid-cols-[0.8fr_1.2fr] lg:gap-16 lg:py-20">
            <div>
              <p className="eyebrow">Maqsadimiz</p>
              <h2 className="font-editorial-heading mt-3 text-3xl font-semibold leading-tight sm:text-4xl">
                Yordam so&apos;rashni osonroq qilish
              </h2>
            </div>
            <div className="space-y-5 text-base leading-relaxed text-muted-foreground">
              <p>
                Huquqiy masala paydo bo&apos;lganda, qayerdan boshlashni bilishning o&apos;zi
                qiyin bo&apos;lishi mumkin. Themis murojaatni tushunarli bosqichlarga
                ajratadi: vaziyatni bayon qilish, dastlabki yo&apos;nalishni ko&apos;rish,
                so&apos;ng mutaxassis bilan bog&apos;lanish.
              </p>
              <p>
                Platforma advokatlar katalogi, huquqiy sohalar va dastlabki AI
                tahlilini bir joyga jamlaydi. Qaror esa har doim sizniki; murakkab
                yoki shoshilinch holatlarda bevosita advokatga murojaat qiling.
              </p>
            </div>
          </div>
        </section>

        <section className="border-b bg-secondary/40">
          <div className="container py-14 sm:py-16 lg:py-20">
            <div className="max-w-2xl">
              <p className="eyebrow">Qanday yordam beradi</p>
              <h2 className="font-editorial-heading mt-3 text-3xl font-semibold leading-tight sm:text-4xl">
                Muammodan keyingi qadamgacha
              </h2>
            </div>

            <ol className="mt-9 grid border-y md:grid-cols-3 md:divide-x">
              {PILLARS.map((pillar) => {
                const Icon = pillar.icon;
                return (
                  <li key={pillar.number} className="py-6 md:px-6 md:first:pl-0 md:last:pr-0">
                    <div className="flex items-center justify-between">
                      <span className="font-editorial-heading text-3xl font-semibold text-primary">
                        {pillar.number}
                      </span>
                      <Icon className="h-5 w-5 text-accent" aria-hidden />
                    </div>
                    <h3 className="mt-5 text-lg font-semibold">{pillar.title}</h3>
                    <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                      {pillar.body}
                    </p>
                  </li>
                );
              })}
            </ol>
          </div>
        </section>

        <section className="bg-[#EEE9DF]">
          <div className="container flex flex-col gap-6 py-12 sm:flex-row sm:items-center sm:justify-between sm:py-14">
            <div>
              <p className="eyebrow">Keyingi qadam sizdan</p>
              <h2 className="font-editorial-heading mt-2 text-2xl font-semibold sm:text-3xl">
                Huquqiy savolingizni bugun tartibga soling
              </h2>
            </div>
            <Button asChild size="lg">
              <Link href="/ai-chat">
                Boshlash
                <ArrowRight className="ml-2 h-4 w-4" aria-hidden />
              </Link>
            </Button>
          </div>
        </section>
      </main>

      <EditorialFooter />
    </div>
  );
}
