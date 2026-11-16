// Client for the entries API (contract: src/lib/types.ts).
// While a route is not built yet Next answers with an HTML 404; in that
// case the call falls back to the local mock, so the UI works either way.
import type { Locale } from "@/i18n/routing";
import type { ApiError, EntriesPage, EntryDTO } from "@/lib/types";
import * as mock from "./mock";

// returns null when the route itself does not exist
async function send(url: string, init?: RequestInit): Promise<Response | null> {
  const res = await fetch(url, init);
  const isJson = res.headers.get("content-type")?.includes("application/json");
  if (res.status === 404 && !isJson) return null;
  if (!res.ok) {
    const body: Partial<ApiError> = isJson ? await res.json() : {};
    throw new Error(body.error ?? `HTTP ${res.status}`);
  }
  return res;
}

export async function createEntry(
  text: string,
  locale: Locale,
): Promise<EntryDTO> {
  const res = await send("/api/entries", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, locale }),
  });
  return res ? res.json() : mock.createEntry(text, locale);
}

export async function listEntries(
  limit = 10,
  cursor: string | null = null,
): Promise<EntriesPage> {
  const query = new URLSearchParams({ limit: String(limit) });
  if (cursor) query.set("cursor", cursor);
  const res = await send(`/api/entries?${query}`);
  return res ? res.json() : mock.listEntries(limit, cursor);
}

export async function deleteEntry(id: string): Promise<void> {
  const res = await send(`/api/entries/${id}`, { method: "DELETE" });
  if (!res) await mock.deleteEntry(id);
}

export async function reanalyzeEntry(id: string): Promise<EntryDTO> {
  const res = await send(`/api/entries/${id}/reanalyze`, { method: "POST" });
  return res ? res.json() : mock.reanalyzeEntry(id);
}
