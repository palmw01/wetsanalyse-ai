// Beheer van de eigen documenten (ADR-019 D9, K9): alle documenten met eigenaar en metadata, nooit de inhoud, met de som per
// eigenaar; en alles van één gebruiker verwijderen (bij vertrek), met een verplichte reden. Verwijderen vraagt een beheerder
// mét 2FA: die gaat uit de sessie mee, en `admin: true` toetst het hier al.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";

export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  return proxy(`/v1/admin/documenten${new URL(req.url).search}`, { admin: true });
}

export async function DELETE(req: Request) {
  const door = await sessionUserId();
  if (!door) return geenSessie();
  return proxy(`/v1/admin/documenten${new URL(req.url).search}`, {
    method: "DELETE", admin: true, headers: { "X-User-Id": door },
  });
}
