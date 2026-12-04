// Een stuk in de kennisbank opnieuw bekeken (plan contenttoets-bronnen, P7): de volgende herbeoordeling over een jaar.
// Beheerder mét 2FA, in de audit.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

export async function POST(_req: Request, { params }: Ctx) {
  const door = await sessionUserId();
  if (!door) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/admin/kennisbank/${pathSegment(id)}/herbeoordeeld`, { method: "POST", admin: true, headers: { "X-User-Id": door } });
}
