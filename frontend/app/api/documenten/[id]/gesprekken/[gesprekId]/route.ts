// Een eigen document aan een eigen gesprek koppelen of ervan losmaken (ADR-019); de api toetst dat het gesprek van deze
// gebruiker is en bewaakt het aantal per gesprek (409 `limiet_gesprek`).
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string; gesprekId: string }> };

export async function PUT(_req: Request, { params }: Ctx) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const { id, gesprekId } = await params;
  return proxy(`/v1/documenten/${pathSegment(id)}/gesprekken/${pathSegment(gesprekId)}`, {
    method: "PUT", headers: { "X-User-Id": userid },
  });
}

export async function DELETE(_req: Request, { params }: Ctx) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const { id, gesprekId } = await params;
  return proxy(`/v1/documenten/${pathSegment(id)}/gesprekken/${pathSegment(gesprekId)}`, {
    method: "DELETE", headers: { "X-User-Id": userid },
  });
}
