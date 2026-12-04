// Na de vrijgave: de tekst van het document van een kennisvoorstel, per pagina (plan contenttoets-bronnen, T2). Een
// beheerder mét 2FA, met zijn naam in de audit; de query (`van`, `tot`) gaat ongewijzigd mee.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

export async function GET(req: Request, { params }: Ctx) {
  const door = await sessionUserId();
  if (!door) return geenSessie();
  const { id } = await params;
  const qs = new URL(req.url).search;
  return proxy(`/v1/admin/kennisvoorstellen/${pathSegment(id)}/paginas${qs}`, { admin: true, headers: { "X-User-Id": door } });
}
