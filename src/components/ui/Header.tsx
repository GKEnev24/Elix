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
    <div className="sticky top-0 z-10 px-3 pt-3 sm:px-8 sm:pt-6">
      <header className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded-[28px] border border-white/90 bg-white/70 py-2 pr-3 pl-5 shadow-[0_10px_30px_rgb(91_85_214/0.10)] backdrop-blur-lg lg:rounded-full">
        <Link
          href="/"
          className="font-display flex min-h-11 items-center gap-2.5 text-[22px] font-extrabold"
        >
          <span aria-hidden className="bg-logo size-[26px] rounded-full" />
          {t("appName")}
        </Link>

        <div
          role="group"
          aria-label={t("language")}
          className="flex rounded-full bg-[#ecebfa] p-[3px] text-[13px] font-semibold lg:order-last"
        >
          {routing.locales.map((l) => (
            <Link
              key={l}
              href={pathname}
              locale={l}
              aria-label={t(`localeName.${l}`)}
              aria-current={l === locale ? "true" : undefined}
              className={`flex min-h-[38px] min-w-11 items-center justify-center rounded-full uppercase ${
                l === locale
                  ? "bg-white text-foreground shadow-[0_2px_6px_rgb(37_35_74/0.12)]"
                  : "text-muted"
              }`}
            >
              {l}
            </Link>
          ))}
        </div>

        <nav
          aria-label={t("navLabel")}
          className="-ml-3 flex w-full gap-1 overflow-x-auto text-[15px] font-medium [scrollbar-width:none] lg:ml-0 lg:w-auto"
        >
          {NAV.map(({ href, key }) => {
            const active = pathname === href || pathname.startsWith(`${href}/`);
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={`flex min-h-11 items-center rounded-full px-4 whitespace-nowrap transition-colors ${
                  active
                    ? "bg-primary-gradient font-semibold text-white"
                    : "text-muted hover:text-foreground"
                }`}
              >
                {t(`nav.${key}`)}
              </Link>
            );
          })}
        </nav>
      </header>
    </div>
  );
}
