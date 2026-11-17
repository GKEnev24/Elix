export interface ChatMessage {
  role: "system" | "user" | "assistant";
  content: string;
}

const TIMEOUT_MS = 60_000;

function config() {
  return {
    url: (process.env.OLLAMA_URL ?? "http://localhost:11434").replace(/\/+$/, ""),
    model: process.env.OLLAMA_MODEL ?? "qwen-local:latest",
  };
}

// sends a chat request that must answer with JSON matching the given schema
export async function chatJSON(
  messages: ChatMessage[],
  schema: Record<string, unknown>,
): Promise<unknown> {
  const { url, model } = config();

  let res: Response;
  try {
    res = await fetch(`${url}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model,
        messages,
        stream: false,
        format: schema,
        // the default context is too small for the prompt, examples and a long entry
        options: { temperature: 0.3, num_ctx: 8192 },
      }),
      signal: AbortSignal.timeout(TIMEOUT_MS),
      cache: "no-store",
    });
  } catch (err) {
    const timedOut = err instanceof Error && err.name === "TimeoutError";
    throw new Error(
      timedOut ? "Ollama request timed out" : "Ollama is not reachable",
      { cause: err },
    );
  }

  if (!res.ok) {
    throw new Error(`Ollama answered with status ${res.status}`);
  }

  const data = (await res.json()) as { message?: { content?: unknown } };
  const content = data.message?.content;
  if (typeof content !== "string" || content.trim() === "") {
    throw new Error("Ollama returned an empty message");
  }

  try {
    return JSON.parse(content);
  } catch (err) {
    throw new Error("Ollama returned invalid JSON", { cause: err });
  }
}
