import { useTranslations } from "next-intl";
import { buttonClass } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Chip";
import { EmotionFace, emotionGradient } from "@/components/ui/EmotionFace";
import { Link } from "@/i18n/navigation";
import type { SuggestionType } from "@/lib/emotions";
import type { Analysis } from "@/lib/types";
import { CrisisCard } from "./CrisisCard";

const LEVELS = [1, 2, 3, 4, 5];

const SUGGESTION_DOTS: Record<SuggestionType, string> = {
  breathing: "linear-gradient(145deg, #b6f0d6, #7fd8c0)",
  planning: "linear-gradient(145deg, #ddd2ff, #b5a2f6)",
  rest: "linear-gradient(145deg, #c4dfff, #8db8f7)",
  social: "linear-gradient(145deg, #ffe08a, #ffb86b)",
  activity: "linear-gradient(145deg, #ffd3c7, #ff9f8f)",
};

const heading = "font-display text-[17px] font-bold";

// content only; the caller decides which card it sits in
export function AnalysisCard({ analysis }: { analysis: Analysis }) {
  const t = useTranslations("journal.analysis");
  const te = useTranslations("emotions");
  const hasBreathing = analysis.suggestions.some((s) => s.type === "breathing");

  return (
    <div className="flex flex-col gap-[22px]">
      <section className="flex flex-col gap-3">
        <h3 className="font-display text-[22px] font-bold">{t("emotions")}</h3>
        <ul className="grid grid-cols-[repeat(auto-fit,minmax(104px,1fr))] gap-3">
          {analysis.emotions.map(({ key, intensity }) => (
            <li
              key={key}
              className="flex flex-col items-center gap-2 rounded-[22px] px-2 py-4 text-center"
              style={{ background: emotionGradient(key) }}
            >
              <EmotionFace emotion={key} />
              <strong className="text-[15px]">{te(`emotion.${key}`)}</strong>
              <span aria-hidden className="flex gap-1">
                {LEVELS.map((level) => (
                  <span
                    key={level}
                    className={`size-[9px] rounded-full ${
                      level <= intensity ? "bg-foreground" : "bg-foreground/20"
                    }`}
                  />
                ))}
              </span>
              <span className="text-xs text-ink-soft">
                {t("intensity", { value: intensity })}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section className="flex flex-col gap-2.5">
        <h3 className={heading}>{t("triggers")}</h3>
        <div className="flex flex-wrap gap-2">
          {analysis.triggers.map((key, i) => (
            <Chip key={key} tone={i} size="md">
              {te(`trigger.${key}`)}
            </Chip>
          ))}
        </div>
      </section>

      <section className="bg-reflection flex flex-col gap-2 rounded-[20px] px-5 py-[18px]">
        <h3 className={heading}>{t("reflection")}</h3>
        <p className="text-[15px] leading-relaxed text-ink-soft">
          {analysis.reflection}
        </p>
      </section>

      {analysis.crisis ? (
        <CrisisCard />
      ) : (
        <section className="flex flex-col gap-2.5">
          <h3 className={heading}>{t("suggestions")}</h3>
          <ul className="flex flex-col gap-2 text-[15px] leading-normal">
            {analysis.suggestions.map((s, i) => (
              <li key={i} className="flex items-start gap-3">
                <span
                  aria-hidden
                  className="mt-[7px] size-2.5 flex-none rounded-full"
                  style={{ background: SUGGESTION_DOTS[s.type] }}
                />
                <span>
                  <strong>{te(`suggestion.${s.type}`)}.</strong> {s.text}
                </span>
              </li>
            ))}
          </ul>
          {hasBreathing && (
            <Link href="/breathe" className={buttonClass("mint", "self-start")}>
              <svg
                aria-hidden
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
              >
                <path d="M3 9h11a3 3 0 1 0-3-3M3 14h15a3 3 0 1 1-3 3M3 19h6" />
              </svg>
              {t("tryBreathing")}
            </Link>
          )}
        </section>
      )}

      <p className="text-[13px] text-muted">{t("disclaimer")}</p>
    </div>
  );
}
