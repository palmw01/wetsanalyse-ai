// Een stuk in de kennisbank intrekken, met een reden (spoor E D8): de inhoud blijft, Lex zoekt er niet meer in.
// Beheerder mét 2FA.
import { proxy, readBody } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

export async function POST(req: Request, { params }: Ctx) {
  const door = await sessionUserId();
  if (!door) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/admin/kennisbank/${pathSegment(id)}/intrekken`, {
    method: "POST", body: await readBody(req), admin: true,
    headers: { "Content-Type": "application/json", "X-User-Id": door },
  });
}
