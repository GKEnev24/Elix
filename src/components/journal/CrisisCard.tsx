import { useTranslations } from "next-intl";

const HELPLINE = "116 111";
const EMERGENCY = "112";

export function CrisisCard() {
  const t = useTranslations("journal.crisis");

  return (
    <div className="rounded-2xl bg-accent-soft p-5">
      <h3 className="text-lg font-semibold">{t("title")}</h3>
      <p className="mt-2 text-sm">{t("text")}</p>
      <ul className="mt-4 flex flex-col gap-2 text-sm">
        <li className="rounded-2xl bg-surface px-4 py-3">{t("adult")}</li>
        <li className="rounded-2xl bg-surface px-4 py-3">
          <a
            href={`tel:${HELPLINE.replace(" ", "")}`}
            className="font-semibold text-accent-strong underline"
          >
            {HELPLINE}
          </a>{" "}
          {t("helpline")}
        </li>
        <li className="rounded-2xl bg-surface px-4 py-3">
          <a
            href={`tel:${EMERGENCY}`}
            className="font-semibold text-accent-strong underline"
          >
            {EMERGENCY}
          </a>{" "}
          {t("emergency")}
        </li>
      </ul>
    </div>
  );
}
