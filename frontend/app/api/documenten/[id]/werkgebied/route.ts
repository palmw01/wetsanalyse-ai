// Een eigen document in een werkgebied delen of weer privé maken (ADR-019, plan fase 5, 5e). Na het delen leest iedere
// gebruiker het; de api toetst dat het document van deze gebruiker is (403 voor een ander) en dat het werkgebied bestaat.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

export async function PUT(req: Request, { params }: Ctx) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/documenten/${pathSegment(id)}/werkgebied`, {
    method: "PUT", headers: { "X-User-Id": userid, "Content-Type": "application/json" }, body: await req.text(),
  });
}

export async function DELETE(_req: Request, { params }: Ctx) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/documenten/${pathSegment(id)}/werkgebied`, { method: "DELETE", headers: { "X-User-Id": userid } });
}
