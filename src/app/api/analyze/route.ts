import { z } from "zod";
import { routing } from "@/i18n/routing";
import { analyzeEntry } from "@/lib/ai";

const bodySchema = z.object({
  text: z.string().trim().min(1).max(5000),
  locale: z.enum(routing.locales),
});

export async function POST(request: Request) {
  let json: unknown;
  try {
    json = await request.json();
  } catch {
    return Response.json({ error: "Body must be JSON" }, { status: 400 });
  }

  const body = bodySchema.safeParse(json);
  if (!body.success) {
    return Response.json(
      { error: "Expected { text: 1-5000 characters, locale: bg | en }" },
      { status: 400 },
    );
  }

  try {
    const analysis = await analyzeEntry(body.data.text, body.data.locale);
    return Response.json(analysis);
  } catch (err) {
    console.error("analyze failed", err);
    return Response.json({ error: "Analysis is not available right now" }, { status: 502 });
  }
}
