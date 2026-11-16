"use client";

import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/Button";
import { StateMessage } from "@/components/ui/StateMessage";

export default function LocaleError({ retry }: { retry: () => void }) {
  const t = useTranslations("common");

  return (
    <StateMessage tone="error" title={t("error.title")} text={t("error.text")}>
      <Button variant="secondary" onClick={() => retry()}>
        {t("error.retry")}
      </Button>
    </StateMessage>
  );
}
