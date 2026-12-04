// Kennisvoorstellen (plan contenttoets-bronnen): behouden op beleid bij een bevinding "niet in de bron", met de bron.
// GET: mijn voorstellen (met `gesprek_id` en `run_id` die van één toets); POST: indienen. Alle query-parameters gaan mee.
import { proxy, readBody } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";

export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const qs = new URL(req.url).search;
  return proxy(`/v1/kennisvoorstellen${qs}`, { headers: { "X-User-Id": userid } });
}

export async function POST(req: Request) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  return proxy("/v1/kennisvoorstellen", {
    method: "POST", body: await readBody(req),
    headers: { "Content-Type": "application/json", "X-User-Id": userid },
  });
}
