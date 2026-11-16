import { useTranslations } from "next-intl";
import { Card } from "@/components/ui/Card";
import { Chip } from "@/components/ui/Chip";
import { Link } from "@/i18n/navigation";
import { EMOTION_COLORS } from "@/lib/emotions";
import type { Analysis } from "@/lib/types";
import { CrisisCard } from "./CrisisCard";

const LEVELS = [1, 2, 3, 4, 5];

export function AnalysisCard({ analysis }: { analysis: Analysis }) {
  const t = useTranslations("journal.analysis");
  const te = useTranslations("emotions");

  return (
    <Card className="flex flex-col gap-6">
      <section>
        <h3 className="text-xs font-semibold tracking-wide text-muted uppercase">
          {t("emotions")}
        </h3>
        <ul className="mt-3 flex flex-col gap-2">
          {analysis.emotions.map(({ key, intensity }) => (
            <li key={key} className="flex items-center justify-between gap-3">
              <Chip color={EMOTION_COLORS[key]}>{te(`emotion.${key}`)}</Chip>
              <span
                role="img"
                aria-label={t("intensity", { value: intensity })}
                className="flex gap-1"
              >
                {LEVELS.map((level) => (
                  <span
                    key={level}
                    className="size-2.5 rounded-full bg-line"
                    style={
                      level <= intensity
                        ? { backgroundColor: EMOTION_COLORS[key] }
                        : undefined
                    }
                  />
                ))}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h3 className="text-xs font-semibold tracking-wide text-muted uppercase">
          {t("triggers")}
        </h3>
        <div className="mt-3 flex flex-wrap gap-2">
          {analysis.triggers.map((key) => (
            <Chip key={key}>{te(`trigger.${key}`)}</Chip>
          ))}
        </div>
      </section>

      <section>
        <h3 className="text-xs font-semibold tracking-wide text-muted uppercase">
          {t("reflection")}
        </h3>
        <p className="mt-2 text-sm leading-relaxed sm:text-base">{analysis.reflection}</p>
      </section>

      {analysis.crisis ? (
        <CrisisCard />
      ) : (
        <section>
          <h3 className="text-xs font-semibold tracking-wide text-muted uppercase">
            {t("suggestions")}
          </h3>
          <ul className="mt-3 flex flex-col gap-2">
            {analysis.suggestions.map((s, i) => (
              <li key={i} className="rounded-2xl bg-background px-4 py-3">
                <p className="text-xs font-medium text-accent-strong">
                  {te(`suggestion.${s.type}`)}
                </p>
                <p className="mt-0.5 text-sm">{s.text}</p>
                {s.type === "breathing" && (
                  <Link
                    href="/breathe"
                    className="mt-2 inline-block text-sm font-medium text-accent-strong underline"
                  >
                    {t("tryBreathing")}
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className="border-t border-line pt-4 text-xs text-muted">
        {t("disclaimer")}
      </p>
    </Card>
  );
}
