// Een eigen kennisvoorstel aanvullen waar de beheerder om vroeg (plan contenttoets-bronnen, T3).
import { proxy, readBody } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

export async function PATCH(req: Request, { params }: Ctx) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/kennisvoorstellen/${pathSegment(id)}`, {
    method: "PATCH", body: await readBody(req), headers: { "Content-Type": "application/json", "X-User-Id": userid },
  });
}
