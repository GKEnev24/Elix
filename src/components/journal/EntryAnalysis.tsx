"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/Button";
import { Spinner, StateMessage } from "@/components/ui/StateMessage";
import type { EntryDTO } from "@/lib/types";
import { AnalysisCard } from "./AnalysisCard";
import { reanalyzeEntry } from "./api";

interface Props {
  entry: EntryDTO;
  onChange: (entry: EntryDTO) => void;
}

// analysis card, or a retry block when the analysis is missing
export function EntryAnalysis({ entry, onChange }: Props) {
  const t = useTranslations("journal.analysis");
  const [status, setStatus] = useState<"idle" | "loading" | "error">("idle");

  if (entry.analysis) return <AnalysisCard analysis={entry.analysis} />;
  if (status === "loading") return <Spinner label={t("retrying")} />;

  async function retry() {
    setStatus("loading");
    try {
      const updated = await reanalyzeEntry(entry.id);
      setStatus(updated.analysis ? "idle" : "error");
      onChange(updated);
    } catch {
      setStatus("error");
    }
  }

  return (
    <StateMessage
      tone={status === "error" ? "error" : "neutral"}
      title={t("failedTitle")}
      text={status === "error" ? t("retryFailed") : t("failedText")}
    >
      <Button variant="secondary" onClick={retry}>
        {t("retry")}
      </Button>
    </StateMessage>
  );
}
