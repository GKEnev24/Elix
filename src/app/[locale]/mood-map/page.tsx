import { getTranslations, setRequestLocale } from "next-intl/server";

export default async function MoodMapPage({
  params,
}: PageProps<"/[locale]/mood-map">) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations();

  return (
    <section>
      <h1 className="text-2xl font-semibold">{t("moodmap.title")}</h1>
      <p className="mt-2 opacity-70">{t("common.comingSoon")}</p>
    </section>
  );
}
