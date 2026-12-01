// Eén eigen document (ADR-019): de status (ook een grafsteen) en verwijderen. Van een ander geeft de api 404.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

export async function GET(_req: Request, { params }: Ctx) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/documenten/${pathSegment(id)}`, { headers: { "X-User-Id": userid } });
}

export async function DELETE(_req: Request, { params }: Ctx) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/documenten/${pathSegment(id)}`, { method: "DELETE", headers: { "X-User-Id": userid } });
}
