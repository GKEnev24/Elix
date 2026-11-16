import { getTranslations, setRequestLocale } from "next-intl/server";
import { EntryList } from "@/components/journal/EntryList";

export default async function HistoryPage({
  params,
}: PageProps<"/[locale]/history">) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("history");

  return (
    <section className="mx-auto flex w-full max-w-4xl flex-col gap-6">
      <div className="px-1.5">
        <h1 className="font-display text-[32px] font-extrabold tracking-tight sm:text-[42px]">{t("title")}</h1>
        <p className="mt-2 text-[17px] text-muted">{t("subtitle")}</p>
      </div>
      <EntryList />
    </section>
  );
}
