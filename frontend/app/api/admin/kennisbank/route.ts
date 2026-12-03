// Beheer van de kennisbank (ADR-019 plan fase 5, 5f; spoor E D6, D8): alle stukken, ook ingetrokken versies, en een stuk
// uploaden met versie, datum en soort. Uploaden vraagt een beheerder mét 2FA, die in de audit staat: hij gaat uit de
// sessie mee. De body stroomt door zoals bij een eigen document (`app/api/documenten/route.ts`).
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";

export const dynamic = "force-dynamic";

/** Ruim voor 50 MB over een trage lijn; de grens geldt tot de headers. */
const UPLOAD_TIMEOUT_MS = 180_000;

export async function GET(req: Request) {
  return proxy(`/v1/admin/kennisbank${new URL(req.url).search}`, { admin: true });
}

export async function POST(req: Request) {
  const door = await sessionUserId();
  if (!door) return geenSessie();
  const headers: Record<string, string> = {
    "X-User-Id": door,
    "Content-Type": req.headers.get("content-type") ?? "application/octet-stream",
  };
  const lengte = req.headers.get("content-length");
  if (lengte && /^\d+$/.test(lengte)) headers["Content-Length"] = lengte;
  return proxy(`/v1/admin/kennisbank${new URL(req.url).search}`, {
    method: "POST", body: req.body, admin: true, headers, timeoutMs: UPLOAD_TIMEOUT_MS,
  });
}
