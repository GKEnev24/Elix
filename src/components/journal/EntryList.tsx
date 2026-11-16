"use client";

import { useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Button, buttonClass } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Chip";
import { Spinner, StateMessage } from "@/components/ui/StateMessage";
import { Link } from "@/i18n/navigation";
import { EMOTION_COLORS } from "@/lib/emotions";
import type { EntryDTO } from "@/lib/types";
import { deleteEntry, listEntries } from "./api";
import { EntryAnalysis } from "./EntryAnalysis";

const PAGE_SIZE = 10;

export function EntryList() {
  const t = useTranslations("history");
  const [entries, setEntries] = useState<EntryDTO[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [loadingMore, setLoadingMore] = useState(false);
  const [moreFailed, setMoreFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    listEntries(PAGE_SIZE)
      .then((page) => {
        if (cancelled) return;
        setEntries(page.entries);
        setCursor(page.nextCursor);
        setStatus("ready");
      })
      .catch(() => {
        if (!cancelled) setStatus("error");
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  async function loadMore() {
    setLoadingMore(true);
    setMoreFailed(false);
    try {
      const page = await listEntries(PAGE_SIZE, cursor);
      setEntries((prev) => [...prev, ...page.entries]);
      setCursor(page.nextCursor);
    } catch {
      setMoreFailed(true);
    } finally {
      setLoadingMore(false);
    }
  }

  if (status === "loading") return <Spinner label={t("loading")} />;

  if (status === "error") {
    return (
      <StateMessage tone="error" title={t("loadError")}>
        <Button
          variant="secondary"
          onClick={() => {
            setStatus("loading");
            setAttempt((n) => n + 1);
          }}
        >
          {t("retry")}
        </Button>
      </StateMessage>
    );
  }

  if (entries.length === 0) {
    return (
      <StateMessage title={t("emptyTitle")} text={t("emptyText")}>
        <Link href="/journal" className={buttonClass("primary")}>
          {t("emptyCta")}
        </Link>
      </StateMessage>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <ul className="flex flex-col gap-3">
        {entries.map((entry) => (
          <EntryItem
            key={entry.id}
            entry={entry}
            onChange={(updated) =>
              setEntries((prev) =>
                prev.map((e) => (e.id === updated.id ? updated : e)),
              )
            }
            onDeleted={() =>
              setEntries((prev) => prev.filter((e) => e.id !== entry.id))
            }
          />
        ))}
      </ul>
      {moreFailed && (
        <p role="alert" className="text-center text-sm text-danger">
          {t("loadError")}
        </p>
      )}
      {cursor && (
        <Button
          variant="secondary"
          className="self-center"
          disabled={loadingMore}
          onClick={loadMore}
        >
          {loadingMore ? t("loading") : t("loadMore")}
        </Button>
      )}
    </div>
  );
}

interface ItemProps {
  entry: EntryDTO;
  onChange: (entry: EntryDTO) => void;
  onDeleted: () => void;
}

function EntryItem({ entry, onChange, onDeleted }: ItemProps) {
  const t = useTranslations("history");
  const te = useTranslations("emotions");
  const locale = useLocale();
  const [open, setOpen] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteFailed, setDeleteFailed] = useState(false);

  const date = new Intl.DateTimeFormat(locale, {
    weekday: "long",
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(entry.createdAt));
  const panelId = `entry-${entry.id}`;

  async function remove() {
    setDeleting(true);
    setDeleteFailed(false);
    try {
      await deleteEntry(entry.id);
      onDeleted();
    } catch {
      setDeleting(false);
      setDeleteFailed(true);
    }
  }

  return (
    <li className="glass rounded-[28px]">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((v) => !v)}
        className="flex w-full flex-col gap-2.5 rounded-[28px] p-5 text-left sm:p-[26px]"
      >
        <span className="flex w-full items-center justify-between gap-3 text-sm text-muted">
          <span className="first-letter:uppercase">{date}</span>
          <span className="font-semibold text-accent-strong">
            {open ? t("close") : t("open")}
          </span>
        </span>
        {!open && <span className="line-clamp-2 text-[15px]">{entry.text}</span>}
        <span className="flex flex-wrap gap-1.5">
          {entry.analysis ? (
            entry.analysis.emotions.map(({ key }) => (
              <Chip key={key} color={EMOTION_COLORS[key]}>
                {te(`emotion.${key}`)}
              </Chip>
            ))
          ) : (
            <Chip>{t("noAnalysis")}</Chip>
          )}
        </span>
      </button>

      {open && (
        <div id={panelId} className="flex flex-col gap-5 px-5 pb-5 sm:px-[26px] sm:pb-[26px]">
          <p className="rounded-[20px] border-[1.5px] border-line bg-white/60 px-5 py-4 text-[15px] leading-relaxed whitespace-pre-wrap">
            {entry.text}
          </p>
          <EntryAnalysis entry={entry} onChange={onChange} />
          <div className="flex flex-wrap items-center justify-end gap-2">
            {confirming ? (
              <>
                <span className="mr-auto text-sm">{t("confirmDelete")}</span>
                <Button
                  variant="ghost"
                  disabled={deleting}
                  onClick={() => setConfirming(false)}
                >
                  {t("cancel")}
                </Button>
                <Button variant="danger" disabled={deleting} onClick={remove}>
                  {deleting ? t("deleting") : t("delete")}
                </Button>
              </>
            ) : (
              <Button variant="ghost" onClick={() => setConfirming(true)}>
                {t("delete")}
              </Button>
            )}
          </div>
          {deleteFailed && (
            <p role="alert" className="text-right text-sm text-danger">
              {t("deleteError")}
            </p>
          )}
        </div>
      )}
    </li>
  );
}
