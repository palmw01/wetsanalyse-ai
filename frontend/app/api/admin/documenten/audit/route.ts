// De audit van de eigen documenten (ADR-019 D9), filterbaar op eigenaar en handeling. Alleen metadata.
import { proxy } from "@/app/api/_lib/proxy";

export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  return proxy(`/v1/admin/documenten/audit${new URL(req.url).search}`, { admin: true });
}
