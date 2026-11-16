import { getTranslations, setRequestLocale } from "next-intl/server";
import { JournalForm } from "@/components/journal/JournalForm";

export default async function JournalPage({
  params,
}: PageProps<"/[locale]/journal">) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("journal");

  return (
    <section className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
        <p className="mt-1 text-muted">{t("subtitle")}</p>
      </div>
      <JournalForm />
    </section>
  );
}
