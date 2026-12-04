// Een eigen kennisvoorstel terugtrekken (plan contenttoets-bronnen): de eigen herkomst gaat eraf, het toetsbesluit
// "behouden op beleid" wordt gewist. Alleen zolang er niet over besloten is.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

export async function POST(_req: Request, { params }: Ctx) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/kennisvoorstellen/${pathSegment(id)}/terugtrekken`, {
    method: "POST", headers: { "X-User-Id": userid },
  });
}
