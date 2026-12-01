// Eén document verwijderen als beheerder (ADR-019 D9), met een verplichte reden (`?reden=`) en 2FA.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

export async function DELETE(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const door = await sessionUserId();
  if (!door) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/admin/documenten/${pathSegment(id)}${new URL(req.url).search}`, {
    method: "DELETE", admin: true, headers: { "X-User-Id": door },
  });
}
