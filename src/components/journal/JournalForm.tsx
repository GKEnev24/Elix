"use client";

import { useState, type FormEvent } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Button, buttonClass } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/StateMessage";
import { Link } from "@/i18n/navigation";
import type { Locale } from "@/i18n/routing";
import type { EntryDTO } from "@/lib/types";
import { createEntry } from "./api";
import { EntryAnalysis } from "./EntryAnalysis";

const MIN_LENGTH = 3;
const MAX_LENGTH = 4000;

export function JournalForm() {
  const t = useTranslations("journal");
  const locale = useLocale() as Locale;
  const [text, setText] = useState("");
  const [status, setStatus] = useState<"idle" | "submitting" | "error">("idle");
  const [entry, setEntry] = useState<EntryDTO | null>(null);

  const trimmed = text.trim();
  const submitting = status === "submitting";
  const canSubmit = trimmed.length >= MIN_LENGTH && !submitting && !entry;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!canSubmit) return;
    setStatus("submitting");
    try {
      setEntry(await createEntry(trimmed, locale));
      setStatus("idle");
    } catch {
      setStatus("error");
    }
  }

  function startNew() {
    setEntry(null);
    setText("");
  }

  return (
    <div className="flex flex-wrap items-start gap-5">
      <Card className="max-w-4xl min-w-0 flex-[1_1_420px]">
        <form onSubmit={submit} className="flex flex-col gap-4">
          <label
            htmlFor="entry-text"
            className="font-display text-[22px] font-bold"
          >
            {t("form.label")}
          </label>
          <textarea
            id="entry-text"
            value={entry ? entry.text : text}
            onChange={(e) => setText(e.target.value)}
            readOnly={submitting || entry !== null}
            maxLength={MAX_LENGTH}
            rows={11}
            placeholder={t("form.placeholder")}
            className="w-full resize-y rounded-[20px] border-[1.5px] border-line bg-surface px-5 py-[18px] text-base leading-relaxed placeholder:text-muted/70 read-only:bg-white/60"
          />

          {entry ? (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p
                role="status"
                className="flex items-center gap-2 text-sm text-[#2f6f5e]"
              >
                <svg
                  aria-hidden
                  width="18"
                  height="18"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M5 12.5l4.5 4.5L19 7.5" />
                </svg>
                {t("result.saved")}
              </p>
              <div className="flex flex-wrap gap-2">
                <Link href="/history" className={buttonClass("secondary")}>
                  {t("result.history")}
                </Link>
                <Button onClick={startNew}>{t("result.another")}</Button>
              </div>
            </div>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm text-muted">
                {text.length} / {MAX_LENGTH}
              </p>
              <Button type="submit" disabled={!canSubmit}>
                {t("form.submit")}
              </Button>
            </div>
          )}

          {status === "error" && (
            <p
              role="alert"
              className="rounded-2xl bg-danger-soft px-4 py-3 text-sm text-danger"
            >
              {t("form.error")}
            </p>
          )}
        </form>
      </Card>

      {(submitting || entry) && (
        <Card className="min-w-0 flex-[1_1_460px]">
          {entry ? (
            <EntryAnalysis entry={entry} onChange={setEntry} />
          ) : (
            <>
              <Spinner label={t("form.analysing")} />
              <p className="text-center text-xs text-muted">{t("form.wait")}</p>
            </>
          )}
        </Card>
      )}
    </div>
  );
}
