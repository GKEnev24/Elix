import type { ApiError } from "@/lib/types";
import { switchToDemoUser } from "@/lib/user";

// switch this browser to the seeded demo user
export async function POST() {
  if (!(await switchToDemoUser())) {
    return Response.json(
      { error: "demo data is missing, run npm run seed" } satisfies ApiError,
      { status: 404 },
    );
  }
  return Response.json({ ok: true });
}
