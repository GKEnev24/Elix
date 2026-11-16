import { useTranslations } from "next-intl";

const HELPLINE = "116 111";
const EMERGENCY = "112";

const row = "rounded-2xl bg-white/80 px-4 py-3";
const phone = "font-bold text-accent-strong underline";

export function CrisisCard() {
  const t = useTranslations("journal.crisis");

  return (
    <div className="bg-highlight rounded-[22px] p-5">
      <h3 className="font-display text-xl font-bold">{t("title")}</h3>
      <p className="mt-2 text-[15px] text-ink-soft">{t("text")}</p>
      <ul className="mt-4 flex flex-col gap-2 text-sm">
        <li className={row}>{t("adult")}</li>
        <li className={row}>
          <a href={`tel:${HELPLINE.replace(" ", "")}`} className={phone}>
            {HELPLINE}
          </a>{" "}
          {t("helpline")}
        </li>
        <li className={row}>
          <a href={`tel:${EMERGENCY}`} className={phone}>
            {EMERGENCY}
          </a>{" "}
          {t("emergency")}
        </li>
      </ul>
    </div>
  );
}
