// Een stuk in de kennisbank wijzigen: titel, versie, datum, geldigheid of soort (spoor E D8). Beheerder mét 2FA.
import { proxy, readBody } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

export async function PATCH(req: Request, { params }: Ctx) {
  const door = await sessionUserId();
  if (!door) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/admin/kennisbank/${pathSegment(id)}`, {
    method: "PATCH", body: await readBody(req), admin: true,
    headers: { "Content-Type": "application/json", "X-User-Id": door },
  });
}
