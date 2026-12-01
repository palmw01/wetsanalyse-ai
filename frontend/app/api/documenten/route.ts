// Eigen documenten (ADR-019): de lijst (*Mijn documenten*, of met `gesprek_id` de bijlagen van één gesprek) en de upload.
// De upload is de kale body met `Content-Type: application/pdf`: hij stroomt zonder buffer door naar de api, die de grens
// bewaakt (413), het type op inhoud toetst (415) en de limieten (409). `proxyClientMaxBodySize` in `next.config.mjs` laat
// de proxy van Next het hele bestand door.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";

export const dynamic = "force-dynamic";

/** Ruim voor 50 MB (de bovengrens van de beheerder) over een trage lijn; de grens geldt tot de headers. */
const UPLOAD_TIMEOUT_MS = 180_000;

export async function GET(req: Request) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  return proxy(`/v1/documenten${new URL(req.url).search}`, { headers: { "X-User-Id": userid } });
}

export async function POST(req: Request) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const headers: Record<string, string> = {
    "X-User-Id": userid,
    "Content-Type": req.headers.get("content-type") ?? "application/octet-stream",
  };
  const lengte = req.headers.get("content-length");
  if (lengte && /^\d+$/.test(lengte)) headers["Content-Length"] = lengte;
  return proxy(`/v1/documenten${new URL(req.url).search}`, {
    method: "POST", body: req.body, headers, timeoutMs: UPLOAD_TIMEOUT_MS,
  });
}
