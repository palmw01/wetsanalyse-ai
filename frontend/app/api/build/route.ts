// De build die deze container levert (`NEXT_PUBLIC_BUILD_ID`, `next.config.mjs`). Een tabblad van vóór een uitrol
// vergelijkt hem met zijn eigen build (`lib/nieuweBuild.ts`) als het code niet kan laden: verschillen ze, dan zegt de
// werkplek "Lex is bijgewerkt" met *Herladen*. Zonder sessie en zonder upstream: een build-id is geen geheim, en een
// verlopen sessie hoort de jurist dezelfde zin te geven.

export const dynamic = "force-dynamic";

export function GET() {
  return Response.json({ build: process.env.NEXT_PUBLIC_BUILD_ID ?? "" }, { headers: { "Cache-Control": "no-store" } });
}
