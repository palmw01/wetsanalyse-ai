// De canonieke tekst per pagina van een eigen document (ADR-019): het documentpaneel markeert er de passage op de offsets in.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

export async function GET(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/documenten/${pathSegment(id)}/paginas${new URL(req.url).search}`, { headers: { "X-User-Id": userid } });
}
