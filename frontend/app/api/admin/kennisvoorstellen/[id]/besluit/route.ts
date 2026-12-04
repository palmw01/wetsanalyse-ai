// Het besluit over een kennisvoorstel (plan contenttoets-bronnen, P4): in behandeling nemen, opnemen of afwijzen.
// Beheerder mét 2FA, en nooit wie het voorstel indiende (vier ogen; de api toetst het).
import { proxy, readBody } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ id: string }> };

export async function POST(req: Request, { params }: Ctx) {
  const door = await sessionUserId();
  if (!door) return geenSessie();
  const { id } = await params;
  return proxy(`/v1/admin/kennisvoorstellen/${pathSegment(id)}/besluit`, {
    method: "POST", body: await readBody(req), admin: true,
    headers: { "Content-Type": "application/json", "X-User-Id": door },
  });
}
