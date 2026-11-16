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
      <div className="px-1.5">
        <h1 className="font-display text-[32px] font-extrabold tracking-tight sm:text-[42px]">{t("title")}</h1>
        <p className="mt-2 text-[17px] text-muted">{t("subtitle")}</p>
      </div>
      <JournalForm />
    </section>
  );
}
