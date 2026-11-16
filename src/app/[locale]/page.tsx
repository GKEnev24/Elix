import { getTranslations, setRequestLocale } from "next-intl/server";

export default async function HomePage({ params }: PageProps<"/[locale]">) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("common");

  return (
    <section>
      <h1 className="text-3xl font-semibold">{t("appName")}</h1>
      <p className="mt-2">{t("tagline")}</p>
    </section>
  );
}
