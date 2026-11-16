"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "@/i18n/navigation";
import { Button } from "./Button";

// switches this browser to the seeded demo user, then opens the Mood Map
export function DemoButton() {
  const t = useTranslations("common.landing");
  const router = useRouter();
  const [status, setStatus] = useState<"idle" | "loading" | "error">("idle");

  async function start() {
    setStatus("loading");
    try {
      const res = await fetch("/api/demo", { method: "POST" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      router.push("/mood-map");
    } catch {
      setStatus("error");
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <Button
        variant="secondary"
        disabled={status === "loading"}
        onClick={start}
      >
        {status === "loading" ? t("demoLoading") : t("demo")}
      </Button>
      {status === "error" && (
        <p role="alert" className="text-sm text-danger">
          {t("demoError")}
        </p>
      )}
    </div>
  );
}
