// Eigen documenten (ADR-019): staan ze op deze omgeving aan, en met welke limieten. Zonder de vlag `DOCUMENTEN` antwoordt
// de api `{aan: false}`; de andere routes zijn dan 404, dus geen paperclip en geen tab.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";

export const dynamic = "force-dynamic";

export async function GET() {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  return proxy("/v1/documenten/stand", { headers: { "X-User-Id": userid } });
}
