"use client";

import { useLocale, useTranslations } from "next-intl";
import { Link, usePathname } from "@/i18n/navigation";
import { routing } from "@/i18n/routing";

const NAV = [
  { href: "/journal", key: "journal" },
  { href: "/history", key: "history" },
  { href: "/mood-map", key: "moodMap" },
  { href: "/breathe", key: "breathe" },
] as const;

export function Header() {
  const t = useTranslations("common");
  const pathname = usePathname();
  const locale = useLocale();

  return (
    <header className="sticky top-0 z-10 border-b border-line bg-background/90 backdrop-blur">
      <div className="mx-auto flex w-full max-w-3xl items-center justify-between gap-4 px-4 pt-3">
        <Link href="/" className="text-lg font-semibold tracking-tight">
          <span className="text-accent-strong">●</span> {t("appName")}
        </Link>

        <div
          role="group"
          aria-label={t("language")}
          className="flex rounded-full border border-line bg-surface p-0.5 text-xs font-medium"
        >
          {routing.locales.map((l) => (
            <Link
              key={l}
              href={pathname}
              locale={l}
              aria-label={t(`localeName.${l}`)}
              aria-current={l === locale ? "true" : undefined}
              className={`rounded-full px-3 py-1.5 uppercase ${
                l === locale ? "bg-accent text-white" : "text-muted"
              }`}
            >
              {l}
            </Link>
          ))}
        </div>
      </div>

      <nav className="mx-auto flex w-full max-w-3xl gap-1 overflow-x-auto [scrollbar-width:none] px-3 py-2 text-sm">
        {NAV.map(({ href, key }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <Link
              key={href}
              href={href}
              aria-current={active ? "page" : undefined}
              className={`whitespace-nowrap rounded-full px-3 py-1.5 transition-colors ${
                active
                  ? "bg-accent-soft font-medium text-accent-strong"
                  : "text-muted hover:text-foreground"
              }`}
            >
              {t(`nav.${key}`)}
            </Link>
          );
        })}
      </nav>
    </header>
  );
}
