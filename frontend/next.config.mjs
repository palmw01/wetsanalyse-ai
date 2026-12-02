/** @type {import('next').NextConfig} */

// Conservatieve security-headers op alle routes. HSTS staat hier omdat TLS op de Azure-ingress eindigt
// en die de header zelf niet zet; browsers negeren hem over http, dus lokaal doet hij niets.
//
// De Content-Security-Policy staat hier NIET meer. Die zet `proxy.ts` per request, met een nonce
// (`lib/csp.ts`), zodat `script-src` geen `'unsafe-inline'` meer nodig heeft voor de inline
// hydration-scripts van Next. Stond hij hier óók, dan golden beide headers tegelijk – en liet de
// statische versie inline scripts gewoon weer toe. Statische bestanden (buiten de matcher van de
// proxy) krijgen dus geen CSP; die renderen ook niets.
const securityHeaders = [
  { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

// De build van deze bundel, ingebakken in de client én de server (`lib/nieuweBuild.ts`). Een tabblad dat openstond
// tijdens een uitrol vergelijkt hem met `/api/build`: verschilt hij, dan zijn de chunks van zijn build weg en zegt de
// werkplek "Lex is bijgewerkt" in plaats van een 404 op een chunk. Elke build een nieuwe, zoals Next zelf doet.
const buildId = process.env.NEXT_PUBLIC_BUILD_ID || `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;

const nextConfig = {
  output: "standalone",
  env: { NEXT_PUBLIC_BUILD_ID: buildId },
  poweredByHeader: false,
  // De proxy (`proxy.ts`) loopt over elke BFF-route en buffert daarvoor de body; standaard tot 10 MB, en daarboven kapt
  // Next hem stil af. Een eigen document mag tot 50 MB zijn (de bovengrens die een beheerder kan zetten, ADR-019 D6):
  // zonder deze grens kwam een groter bestand afgekapt bij de api aan, als een kapotte PDF.
  experimental: { proxyClientMaxBodySize: "51mb" },
  reactStrictMode: true,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
