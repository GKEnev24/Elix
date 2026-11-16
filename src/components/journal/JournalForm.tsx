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
  const canSubmit = trimmed.length >= MIN_LENGTH && status !== "submitting";

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!canSubmit) return;
    setStatus("submitting");
    try {
      setEntry(await createEntry(trimmed, locale));
      setText("");
      setStatus("idle");
    } catch {
      setStatus("error");
    }
  }

  if (status === "submitting") {
    return (
      <Card>
        <Spinner label={t("form.analysing")} />
        <p className="text-center text-xs text-muted">{t("form.wait")}</p>
      </Card>
    );
  }

  if (entry) {
    return (
      <div className="flex flex-col gap-4">
        <p role="status" className="text-sm font-medium text-accent-strong">
          {t("result.saved")}
        </p>
        <blockquote className="rounded-3xl border-l-4 border-accent bg-surface px-5 py-4 text-sm whitespace-pre-wrap">
          {entry.text}
        </blockquote>
        <EntryAnalysis entry={entry} onChange={setEntry} />
        <div className="flex flex-col gap-3 sm:flex-row">
          <Button onClick={() => setEntry(null)}>{t("result.another")}</Button>
          <Link href="/history" className={buttonClass("secondary")}>
            {t("result.history")}
          </Link>
        </div>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <label htmlFor="entry-text" className="sr-only">
        {t("form.label")}
      </label>
      <textarea
        id="entry-text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        maxLength={MAX_LENGTH}
        rows={8}
        placeholder={t("form.placeholder")}
        className="w-full resize-y rounded-3xl border border-line bg-surface p-5 text-base leading-relaxed shadow-sm placeholder:text-muted/70"
      />
      <div className="flex items-center justify-between gap-3">
        <p className="text-xs text-muted">
          {text.length} / {MAX_LENGTH}
        </p>
        <Button type="submit" disabled={!canSubmit}>
          {t("form.submit")}
        </Button>
      </div>
      {status === "error" && (
        <p
          role="alert"
          className="rounded-2xl bg-danger-soft px-4 py-3 text-sm text-danger"
        >
          {t("form.error")}
        </p>
      )}
    </form>
  );
}
