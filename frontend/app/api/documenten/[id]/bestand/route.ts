// Het origineel van een eigen document (ADR-019), als bijlage met `nosniff` van de api: pdf.js leest het in het paneel.
import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";

export async function GET(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  const userid = await sessionUserId();
  if (!userid) return geenSessie();
  const { id } = await params;
  const res = await proxy(`/v1/documenten/${pathSegment(id)}/bestand`, { headers: { "X-User-Id": userid }, timeoutMs: 60_000 });
  // De browser voert het nooit zelf uit (D6.6), en het blijft privé.
  res.headers.set("X-Content-Type-Options", "nosniff");
  res.headers.set("Cache-Control", "private, no-store");
  return res;
}
