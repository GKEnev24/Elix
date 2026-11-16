import { getTranslations, setRequestLocale } from "next-intl/server";
import { buttonClass } from "@/components/ui/Button";
import { DemoButton } from "@/components/ui/DemoButton";
import { Card } from "@/components/ui/Card";
import { Link } from "@/i18n/navigation";

const STEPS = ["write", "understand", "notice"] as const;

export default async function HomePage({ params }: PageProps<"/[locale]">) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("common");

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-10">
      <section className="pt-4 sm:pt-10">
        <p className="text-sm font-semibold text-accent-strong">
          {t("landing.eyebrow")}
        </p>
        <h1 className="font-display mt-2 text-4xl font-extrabold tracking-tight text-balance sm:text-[56px] sm:leading-[1.05]">
          {t("tagline")}
        </h1>
        <p className="mt-4 max-w-xl text-base text-muted sm:text-lg">
          {t("landing.intro")}
        </p>
        <div className="mt-7 flex flex-col gap-3 sm:flex-row sm:items-start">
          <Link href="/journal" className={buttonClass("primary")}>
            {t("landing.start")}
          </Link>
          <DemoButton />
        </div>
      </section>

      <section aria-labelledby="how-title">
        <h2 id="how-title" className="font-display text-[22px] font-bold">
          {t("landing.howTitle")}
        </h2>
        <ol className="mt-4 grid gap-3 sm:grid-cols-3">
          {STEPS.map((step, i) => (
            <li key={step}>
              <Card className="h-full">
                <span className="bg-primary-gradient flex size-9 items-center justify-center rounded-full text-sm font-bold text-white">
                  {i + 1}
                </span>
                <h3 className="font-display mt-4 text-lg font-bold">
                  {t(`landing.steps.${step}.title`)}
                </h3>
                <p className="mt-1 text-sm text-muted">
                  {t(`landing.steps.${step}.text`)}
                </p>
              </Card>
            </li>
          ))}
        </ol>
      </section>

      <p className="bg-highlight rounded-[28px] px-6 py-5 text-sm font-medium">
        {t("disclaimer")}
      </p>
    </div>
  );
}
