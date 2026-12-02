// Edge-veilige Auth.js-config (geen Node-only imports) – gedeeld door de middleware en de volledige
// `auth.ts`. De middleware bundelt dit voor de edge-runtime, dus hier géén `lib/server.ts`/
// `lib/config.ts` (die lezen secrets via node:fs). De providers met hun authorize-logica zitten
// alleen in `auth.ts`; hier staat de route-gate (`authorized`) en het sessie-/JWT-vormgeven.

import type { NextAuthConfig } from "next-auth";
import { DISCLAIMER_COOKIE, DISCLAIMER_PAD, vereistAkkoord } from "@/lib/disclaimer";
import { loginSleutel } from "@/lib/teststrook";
import { isPuntSegment } from "@/lib/url";

export type Role = "beheerder" | "analist";

// Sessieduur (JWT-strategie). De cookie-/bovengrens is de lange duur; de effectieve levensduur per
// login wordt in auth.ts (custom jwt.encode) op LANG of KORT gezet, afhankelijk van de keuze
// "Ingelogd blijven op dit apparaat" (token.rememberMe).
export const SESSIE_LANG = 30 * 24 * 60 * 60; // 30 dagen (onthouden)
export const SESSIE_KORT = 12 * 60 * 60; // 12 uur (niet onthouden)
export const SESSIE_TOKEN = 60 * 60; // 1 uur (ingewisseld accounttoken; de client logt zelf opnieuw in)

// Paden die zonder sessie bereikbaar moeten zijn (login, eenmalige registratie, zelfregistratie
// + hun BFF-routes,
// en de health-check voor Azure en CI – die mag nooit achter de login vallen).
function isPublic(path: string): boolean {
  return (
    path === "/login" ||
    path === "/login/2fa" ||
    path === "/setup" ||
    path === "/api/setup" ||
    // Zelfregistratie: het aanvraagformulier moet zonder sessie bereikbaar zijn – dat is het punt.
    path === "/registreren" ||
    path === "/api/registreren" ||
    path === "/api/login-verify" ||
    path === "/api/login-2fa" ||
    path === "/api/health" ||
    // Welke build de container levert (`lib/nieuweBuild.ts`): ook een tabblad met een verlopen sessie moet na een
    // uitrol "Lex is bijgewerkt" kunnen zeggen.
    path === "/api/build" ||
    // De PoC-disclaimer blijft zonder sessie leesbaar: de tekst gaat over wat deze omgeving is en
    // wat er met je werk kan gebeuren, en dat moet je kunnen nalezen (bv. via een bookmark) zonder
    // eerst in te loggen. Zonder deze vrijstelling zou `!user` (verderop) zo'n bezoek naar /login
    // sturen. De strip in layout.tsx toont zichzelf overigens alleen ná inloggen.
    path === "/disclaimer"
  );
}

// Wat een sessie uit een accounttoken niet mag, ook niet met de beheerderrol: het token zelf
// vermenigvuldigen, de inlog van het account overnemen, of de 2FA van een ander weghalen. Een uitgelekt
// token blijft zo intrekbaar.
function buitenTokenSessie(path: string): boolean {
  return (
    path.startsWith("/api/admin/api-tokens") ||
    path.startsWith("/api/account/password") ||
    path.startsWith("/api/account/2fa") ||
    (path.startsWith("/api/admin/users/") && path.endsWith("/2fa-reset"))
  );
}

// Muterende methodes waarop de Origin-check geldt (CSRF defense-in-depth naast SameSite=Lax).
const MUTEREND = new Set(["POST", "PUT", "PATCH", "DELETE"]);

/**
 * De hosts die als eigen Origin tellen. `AUTH_URL` wint: `main.bicep` zet daar de publieke URL. Een
 * `x-forwarded-host` telt nooit mee: de Azure-ingress geeft die header van de client ongemoeid door
 * (gemeten op acceptatie), dus wie hem gelijk aan zijn Origin zette, kwam langs deze check. Zonder
 * `AUTH_URL` (lokaal) is de `Host` de maat; `nextUrl.host` staat er omdat Next die zelf invult.
 */
function eigenHosts(nextHost: string, headers: Headers): Set<string> {
  const publiek = process.env.AUTH_URL;
  if (publiek) {
    try {
      return new Set([new URL(publiek).host]);
    } catch {
      // Een onbruikbare AUTH_URL valt terug op de lokale regel; Auth.js klaagt er zelf over.
    }
  }
  return new Set([nextHost, headers.get("host")].filter((h): h is string => Boolean(h)));
}

export const authConfig = {
  // De app draait achter de ingress van Azure Container Apps; `Host` is daar de publieke host.
  trustHost: true,
  pages: { signIn: "/login" },
  // Rollende sessie. maxAge is de bovengrens/cookie-levensduur (30 d); de effectieve JWT-levensduur
  // per login (30 d bij "ingelogd blijven", anders 12 u) zet de custom jwt.encode in auth.ts. Een
  // gedeactiveerde/gedegradeerde gebruiker verliest z'n toegang veel sneller: de jwt-callback in
  // auth.ts herverifieert elke ~5 min tegen de API bij elke server-side auth().
  session: { strategy: "jwt", maxAge: SESSIE_LANG, updateAge: 24 * 60 * 60 },
  // Cookie-flags expliciet (defense-in-depth; dit zijn de Auth.js-defaults, maar vastgelegd
  // zodat een library-upgrade ze niet stil kan versoepelen).
  cookies: {
    sessionToken: {
      name:
        process.env.NODE_ENV === "production"
          ? "__Secure-authjs.session-token"
          : "authjs.session-token",
      options: {
        httpOnly: true,
        sameSite: "lax",
        path: "/",
        secure: process.env.NODE_ENV === "production",
      },
    },
  },
  callbacks: {
    // Draait voor elk door de middleware-matcher geraakt request: bepaalt toegang + rol-gate.
    authorized({ auth, request }) {
      const { nextUrl } = request;
      const path = nextUrl.pathname;
      // CSRF defense-in-depth naast SameSite=Lax: een muterende BFF-call moet van de eigen
      // origin komen. Alleen afgedwongen als de browser een Origin-header meestuurt (fetch/POST
      // doet dat altijd; header-loze server-side calls vallen terug op SameSite). Auth.js' eigen
      // /api/auth/* heeft al een CSRF-token en valt buiten de middleware-matcher.
      if (path.startsWith("/api/") && MUTEREND.has(request.method)) {
        const origin = request.headers.get("origin");
        if (origin) {
          let originHost: string | null = null;
          try {
            originHost = new URL(origin).host;
          } catch {
            originHost = null;
          }
          if (!originHost || !eigenHosts(nextUrl.host, request.headers).has(originHost)) {
            return Response.json({ detail: "Origin niet toegestaan." }, { status: 403 });
          }
        }
      }
      // Een `.`/`..`-segment in een BFF-pad is nooit een geldige id, en `fetch` normaliseert het
      // upstream weg – dan komt een route uit bij een ánder endpoint dan waarvoor hij bedoeld is.
      // `nextUrl.pathname` is nog ge-encodeerd, dus `isPuntSegment` pelt de lagen zelf af.
      if (path.startsWith("/api/") && path.split("/").some(isPuntSegment)) {
        return Response.json({ detail: "Ongeldig pad." }, { status: 400 });
      }
      if (isPublic(path)) return true;
      const user = auth?.user;
      if (!user) {
        // Een BFF-route wil een status, geen omleiding: `fetch` volgt de redirect naar /login en krijgt
        // dan HTML met status 200, waarop `res.json()` struikelt. Met een 401 weet de client dat de
        // sessie verlopen is en kan hij zelf naar het inlogscherm (`lib/api.ts` → `naarInloggen`).
        if (path.startsWith("/api/")) {
          return Response.json({ detail: "Niet ingelogd." }, { status: 401 });
        }
        // Zelf omleiden, geen `return false`: `proxy.ts` geeft `auth()` een eigen handler mee, en dan negeert
        // next-auth een `false` en rendert hij de pagina gewoon. Alleen een Response telt.
        const login = new URL("/login", nextUrl);
        const terug = path + nextUrl.search;
        if (terug !== "/") login.searchParams.set("callbackUrl", terug);
        return Response.redirect(login);
      }
      if ((user as { viaToken?: string }).viaToken && buitenTokenSessie(path)) {
        return Response.json({ detail: "Niet met een accounttoken." }, { status: 403 });
      }
      // PoC-disclaimer: ingelogd maar deze sessie nog niet gezien → eerst het disclaimer-scherm.
      // De oorspronkelijke bestemming reist mee als callbackUrl, zodat een deeplink na akkoord
      // alsnog landt. `/api/**` blijft vrijgesteld (zie vereistAkkoord): een redirect naar HTML
      // zou de SSE-streams en elke BFF-fetch breken. `request.cookies` is optioneel benaderd omdat
      // de testfixture in auth.config.test.ts een kaal request-object doorgeeft.
      if (vereistAkkoord(path) && !request.cookies?.get(DISCLAIMER_COOKIE)) {
        const doel = new URL(DISCLAIMER_PAD, nextUrl);
        const terug = path + nextUrl.search;
        if (terug !== "/") doel.searchParams.set("callbackUrl", terug);
        return Response.redirect(doel);
      }
      // Alleen beheerders mogen /beheer en de admin-BFF-routes.
      const role = (user as { role?: Role }).role;
      // De beheer-tabs van het instellingenvenster staan onder /instellingen/beheer, zodat dit
      // één prefix-check blijft. /beheer zelf is nog een doorverwijzing naar dat pad.
      const adminPad =
        path.startsWith("/instellingen/beheer") ||
        path.startsWith("/beheer") ||
        path.startsWith("/api/admin");
      if (adminPad && role !== "beheerder") {
        // Een BFF-route wil een statuscode, geen omleiding: `fetch` volgt de redirect, krijgt de HTML
        // van de homepage met status 200, en dan struikelt `res.json()` op een parsefout in plaats van
        // dat de UI "Alleen voor beheerders" toont. Pagina's willen die omleiding juist wél.
        if (path.startsWith("/api/")) {
          return Response.json({ detail: "Alleen voor beheerders." }, { status: 403 });
        }
        return Response.redirect(new URL("/", nextUrl));
      }
      return true;
    },
    // Userid (inlog-identiteit) + rol + e-mail in het JWT bewaren (Credentials → JWT-sessie).
    jwt({ token, user }) {
      if (user) {
        token.userid = (user as { userid?: string }).userid;
        token.role = (user as { role?: Role }).role;
        token.email = user.email;
        token.rememberMe = (user as { rememberMe?: boolean }).rememberMe === true;
        token.viaToken = (user as { viaToken?: string }).viaToken;
      }
      return token;
    },
    // Userid + rol uit het JWT op de sessie zetten zodat de UI ze kan lezen.
    session({ session, token }) {
      if (session.user) {
        (session.user as { userid?: string }).userid = token.userid as string | undefined;
        (session.user as { role?: Role }).role = token.role as Role | undefined;
        (session.user as { viaToken?: string }).viaToken = token.viaToken as string | undefined;
        // Deze login, voor wat per login geldt in de browser (de testomgeving-strook, lib/teststrook.ts):
        // een nieuwe login of een ander account geeft een andere sleutel.
        (session.user as { loginSleutel?: string }).loginSleutel = loginSleutel(token.userid, token.loginAt);
      }
      return session;
    },
  },
  providers: [], // gevuld in auth.ts (Credentials); leeg hier zodat de edge-bundel licht blijft
} satisfies NextAuthConfig;
