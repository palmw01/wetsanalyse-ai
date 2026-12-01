// De limieten en de bewaartermijn van de eigen documenten (ADR-019 D6, D8). Zetten vraagt een beheerder mét 2FA.
import { proxy, readBody } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";

export const dynamic = "force-dynamic";

export async function GET() {
  return proxy("/v1/admin/documenten/instellingen", { admin: true });
}

export async function PUT(req: Request) {
  const door = await sessionUserId();
  if (!door) return geenSessie();
  return proxy("/v1/admin/documenten/instellingen", {
    method: "PUT", body: await readBody(req), admin: true,
    headers: { "Content-Type": "application/json", "X-User-Id": door },
  });
}
