import { cookies } from "next/headers";
import { db } from "./db";

export const USER_COOKIE = "elix_uid";
export const DEMO_USER_ID = "demo";

const cookieOptions = {
  httpOnly: true,
  sameSite: "lax" as const,
  path: "/",
  maxAge: 60 * 60 * 24 * 365,
};

// read only, safe in server components. null when there is no valid user yet
export async function findUserId(): Promise<string | null> {
  const store = await cookies();
  const id = store.get(USER_COOKIE)?.value;
  if (!id) return null;
  const user = await db.user.findUnique({ where: { id }, select: { id: true } });
  return user?.id ?? null;
}

// creates the user and sets the cookie when missing.
// only call it from route handlers or server actions (cookies can't be set while rendering)
export async function getUserId(): Promise<string> {
  const existing = await findUserId();
  if (existing) return existing;

  const user = await db.user.create({ data: {} });
  const store = await cookies();
  store.set(USER_COOKIE, user.id, cookieOptions);
  return user.id;
}

// points the cookie at the seeded demo user. false when the seed has not been run
export async function switchToDemoUser(): Promise<boolean> {
  const demo = await db.user.findUnique({
    where: { id: DEMO_USER_ID },
    select: { id: true },
  });
  if (!demo) return false;
  const store = await cookies();
  store.set(USER_COOKIE, demo.id, cookieOptions);
  return true;
}
