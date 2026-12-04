// Het origineel van het document van een kennisvoorstel, na de vrijgave (plan contenttoets-bronnen, T2). Altijd als
// bijlage met `nosniff` (de api zet de headers); een beheerder mét 2FA.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

export async function GET(_req: Request, { params }: Ctx) {
  const door = await sessionUserId();
  if (!door) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/admin/kennisvoorstellen/${pathSegment(id)}/bestand`, { admin: true, headers: { "X-User-Id": door } });
}
