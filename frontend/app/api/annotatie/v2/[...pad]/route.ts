import { proxy } from "@/app/api/_lib/proxy";
import { geenSessie, sessionUserId } from "@/app/api/_lib/session";
import { isPuntSegment, pathSegment } from "@/lib/url";

export const dynamic = "force-dynamic";
/** Hoe lang de BFF wacht op de hele kennisgraaf, tegen de standaard van `proxy()` (30 s). */
const GRAAF_TIMEOUT_MS = 90_000;
type Params = { params: Promise<{ pad: string[] }> };
async function forward(req: Request, { params }: Params) {
  const user = await sessionUserId();
  if (!user) return geenSessie();
  const { pad } = await params;
  // Alleen de expliciete node-API; dit is geen generieke upstream-proxy.
  // Alleen het eerste segment op de allowlist toetsen is niet genoeg: een `..` verderop zou upstream
  // weggenormaliseerd worden en buiten de node-API uitkomen. De middleware weigert dat al; dit is
  // het tweede net, want deze route is juist de plek waar een willekeurig pad binnenkomt.
  if (!pad.length || !["weergave", "elementen", "lagen", "node-lagen", "samenhang", "graaf", "knoop", "bepaling", "plaatsen", "capabilities", "verklaringen", "relaties", "impliciet", "diagram", "diagrammen", "sluitendheid", "prullenbak"].includes(pad[0])
    || pad.some(isPuntSegment))
    return Response.json({ detail: "Onbekende annotatieroute." }, { status: 404 });
  return proxy(`/v1/annotatie/${pad.map(pathSegment).join("/")}${new URL(req.url).search}`, {
    method: req.method,
    headers: { "X-User-Id": user, "Content-Type": "application/json" },
    ...(req.method !== "GET" ? { body: await req.text() } : {}),
    // De hele kennisgraaf (`/graaf`, alle regelingen): de api bouwt eerst ~35 MB JSON en stuurt pas dan de headers. Warm
    // kost dat seconden, koud (een nieuwe replica, na een import) veel meer; de api houdt hem warm (`graaf.lus`), en dit
    // is de ruimte voor wat dan nog koud is.
    ...(pad[0] === "graaf" && pad.length === 1 ? { timeoutMs: GRAAF_TIMEOUT_MS } : {}),
  });
}
export const GET = forward;
export const POST = forward;
export const DELETE = forward;
