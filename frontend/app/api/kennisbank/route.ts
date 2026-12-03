// De kennisbank (ADR-019 plan fase 5, 5f): de geldende stukken, voor iedereen (spoor E D6). Lezen gaat daarna langs de
// routes van een eigen document (`/api/documenten/{id}/…`): een stuk is een document met scope `platform`.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";

export const dynamic = "force-dynamic";

export async function GET() {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  return proxy("/v1/kennisbank", { headers: { "X-User-Id": userid } });
}
