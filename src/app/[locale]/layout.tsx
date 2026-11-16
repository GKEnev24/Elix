import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { notFound } from "next/navigation";
import { hasLocale, NextIntlClientProvider } from "next-intl";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { routing } from "@/i18n/routing";
import "../globals.css";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin", "cyrillic"],
});

export function generateStaticParams() {
  return routing.locales.map((locale) => ({ locale }));
}

export async function generateMetadata({
  params,
}: LayoutProps<"/[locale]">): Promise<Metadata> {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) return {};
  const t = await getTranslations({ locale, namespace: "common" });
  return { title: t("appName"), description: t("tagline") };
}

export default async function LocaleLayout({
  children,
  params,
}: LayoutProps<"/[locale]">) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  setRequestLocale(locale);
  const t = await getTranslations("common");

  return (
    <html lang={locale} className={`${inter.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col font-sans">
        <NextIntlClientProvider>
          <header className="flex flex-wrap items-center gap-4 px-4 py-3">
            <Link href="/" className="font-semibold">
              {t("appName")}
            </Link>
            <nav className="flex flex-wrap gap-3 text-sm">
              <Link href="/journal">{t("nav.journal")}</Link>
              <Link href="/history">{t("nav.history")}</Link>
              <Link href="/mood-map">{t("nav.moodMap")}</Link>
              <Link href="/breathe">{t("nav.breathe")}</Link>
            </nav>
          </header>
          <main className="flex-1 px-4 py-6">{children}</main>
          <footer className="px-4 py-4 text-xs opacity-70">
            {t("disclaimer")}
          </footer>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
