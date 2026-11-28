import { describe, expect, it } from "vitest";
import { bronHref, isPuntSegment, normaliseerJci, pathSegment, veiligPad } from "./url";

describe("normaliseerJci", () => {
  it("voegt &z= toe (gelijk aan &g=) als alleen &g= aanwezig is", () => {
    expect(normaliseerJci("jci1.3:c:BWBR0002320&artikel=25&g=2026-04-11")).toBe(
      "jci1.3:c:BWBR0002320&artikel=25&z=2026-04-11&g=2026-04-11",
    );
    expect(normaliseerJci("jci1.3:c:BWBR0002320&artikel=25&lid=1&g=2026-04-11")).toBe(
      "jci1.3:c:BWBR0002320&artikel=25&lid=1&z=2026-04-11&g=2026-04-11",
    );
  });

  it("laat een jci met al een &z= ongemoeid", () => {
    const jci = "jci1.3:c:BWBR0002320&artikel=52a&z=2026-04-11&g=2026-04-11";
    expect(normaliseerJci(jci)).toBe(jci);
  });

  it("laat een jci zonder datum ongemoeid (kale kruisverwijzing)", () => {
    expect(normaliseerJci("jci1.3:c:BWBR0005537&artikel=7:2")).toBe(
      "jci1.3:c:BWBR0005537&artikel=7:2",
    );
  });
});

describe("pathSegment", () => {
  it("encodeert een kale slug met gereserveerde tekens precies één keer", () => {
    // Artikel 4:86 → slug met ':' → moet %3A worden, niet %253A.
    expect(pathSegment("bwbr0005537-art4:86-3")).toBe("bwbr0005537-art4%3A86-3");
  });

  it("dubbel-encodeert een al-geëncodeerde param niet (Next levert params ge-encode aan)", () => {
    expect(pathSegment("bwbr0005537-art4%3A86-3")).toBe("bwbr0005537-art4%3A86-3");
  });

  it("is idempotent: tweemaal toepassen geeft hetzelfde resultaat", () => {
    const once = pathSegment("bwbr0005537-art4:86-3");
    expect(pathSegment(once)).toBe(once);
  });

  it("laat een gewone slug zonder gereserveerde tekens ongemoeid", () => {
    expect(pathSegment("bwbr0004770-art9-lid2")).toBe("bwbr0004770-art9-lid2");
  });

  it("codeert spaties (bv. een profielnaam) correct", () => {
    expect(pathSegment("Mijn Profiel")).toBe("Mijn%20Profiel");
    expect(pathSegment("Mijn%20Profiel")).toBe("Mijn%20Profiel");
  });
  // `encodeURIComponent("..")` is `..`, en `fetch` normaliseert dat upstream weg: dan komt de BFF
  // uit bij een ander endpoint dan de route belooft.
  it.each(["..", ".", "%2E%2E", "%2e", "%252E%252E"])("weigert het punt-segment %s", (v) => {
    expect(() => pathSegment(v)).toThrow();
  });
  // uvicorn decodeert `%2F` tot `/` vóór Starlette routeert: één segment voor de allowlist werd er upstream drie.
  it.each(["wg%2Fdeelvragen%2Fvoorstellen", "wg/verdieping", "wg%252Fverdieping", "a%5Cb", "a\\b"])(
    "weigert een segment met een slash %s",
    (v) => {
      expect(() => pathSegment(v)).toThrow();
    },
  );
});

describe("isPuntSegment", () => {
  it("herkent punt-segmenten door meerdere encoderingslagen heen", () => {
    expect(isPuntSegment("..")).toBe(true);
    expect(isPuntSegment("%2E%2E")).toBe(true);
    expect(isPuntSegment("%252E%252E")).toBe(true);
    expect(isPuntSegment(".%2e")).toBe(true);
  });

  it("laat gewone segmenten en lege delen met rust", () => {
    expect(isPuntSegment("")).toBe(false);
    expect(isPuntSegment("art.9")).toBe(false);
    expect(isPuntSegment("...")).toBe(false);
    expect(isPuntSegment("100%")).toBe(false);
    expect(isPuntSegment("ECLI:NL:HR:2023:563")).toBe(false);
  });

  it("ziet een (gecodeerde) slash als sprong", () => {
    expect(isPuntSegment("wg%2Fverdieping")).toBe(true);
    expect(isPuntSegment("wg%252Fverdieping")).toBe(true);
    expect(isPuntSegment("a%5Cb")).toBe(true);
  });
});

describe("bronHref", () => {
  it("laat de officiële vindplaatsen van een externe bron door (ADR-013), alleen over https", () => {
    for (const link of ["https://zoek.officielebekendmakingen.nl/kst-36123-3",
      "https://deeplink.rechtspraak.nl/uitspraak?id=ECLI:NL:HR:2020:1234",
      "https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:32016R0679",
      "https://data.europa.eu/eli/reg/2016/679/oj"]) expect(bronHref(link)).toBe(link);
    expect(bronHref("http://zoek.officielebekendmakingen.nl/kst-36123-3")).toBeUndefined();
    expect(bronHref("https://zoek.officielebekendmakingen.nl.evil.example/kst")).toBeUndefined();
  });
  it("laat een TOOI-URI door als link (spoor I6), maar geen andere host van overheid.nl", () => {
    const tooi = "https://identifier.overheid.nl/tooi/id/ministerie/mnre1090";
    expect(bronHref(tooi)).toBe(tooi);
    expect(bronHref("http://identifier.overheid.nl/tooi/id/ministerie/mnre1090")).toBeUndefined();
    expect(bronHref("https://identifier.overheid.nl/andere/x")).toBeUndefined();
    expect(bronHref("https://evil.example/tooi/id/x")).toBeUndefined();
  });
  it("geeft bij een kapotte percent-encoding in een graaf-IRI geen link, en gooit niet", () => {
    expect(() => bronHref("urn:bwb:BWBR0004770:artikel:10%")).not.toThrow();
    expect(bronHref("urn:bwb:BWBR0004770:artikel:10%")).toBeUndefined();
  });

  it("maakt van een jci-uri een wetten.overheid.nl-deeplink", () => {
    expect(bronHref("jci1.3:c:BWBR0004770&artikel=9")).toBe(
      "https://wetten.overheid.nl/jci1.3:c:BWBR0004770&artikel=9",
    );
  });

  it("laat een complete wetten.overheid.nl-URL ongemoeid", () => {
    expect(bronHref("https://wetten.overheid.nl/BWBR0004770")).toBe(
      "https://wetten.overheid.nl/BWBR0004770",
    );
  });

  it("weigert een http(s)-URL naar een vreemde host (phishing/host-pinning) → undefined", () => {
    expect(bronHref("https://phish.example/BWBR0004770")).toBeUndefined();
    expect(bronHref("http://wetten.overheid.nl.evil.example/x")).toBeUndefined();
  });

  it("vult &z= aan bij een jci met alleen &g= (deeplink landt zo op de bepaling)", () => {
    expect(bronHref("jci1.3:c:BWBR0002320&artikel=25&lid=1&g=2026-04-11")).toBe(
      "https://wetten.overheid.nl/jci1.3:c:BWBR0002320&artikel=25&lid=1&z=2026-04-11&g=2026-04-11",
    );
  });

  it("weigert een javascript:-URL (XSS) → undefined", () => {
    expect(bronHref("javascript:alert(document.cookie)")).toBeUndefined();
    expect(bronHref("JavaScript:alert(1)")).toBeUndefined();
  });

  it("vertaalt een graaf-IRI naar de deeplink van de bepaling", () => {
    // De agent levert vindplaatsen ook als IRI uit de kennisgraaf. Die achter wetten.overheid.nl
    // plakken levert een klikbare link naar een 404.
    expect(bronHref("urn:bwb:BWBR0004770:artikel:9")).toBe(
      "https://wetten.overheid.nl/jci1.3:c:BWBR0004770&artikel=9",
    );
    expect(bronHref("urn:bwb:BWBR0004770:artikel:2:lid:1")).toBe(
      "https://wetten.overheid.nl/jci1.3:c:BWBR0004770&artikel=2&lid=1",
    );
  });

  it("vertaalt de IRI van een hele wet naar de regelingpagina", () => {
    expect(bronHref("urn:bwb:BWBR0004770")).toBe(
      "https://wetten.overheid.nl/BWBR0004770",
    );
  });

  it("maakt van een kaal BWB-id een regelingpagina", () => {
    expect(bronHref("BWBR0004770")).toBe("https://wetten.overheid.nl/BWBR0004770");
  });

  it("geeft geen link bij een IRI die niet te citeren is", () => {
    // Interne knopen (id/, ref/, begrip/, graph/) hebben geen publieke vindplaats. Dan liever geen
    // link dan een link die ergens anders uitkomt.
    expect(bronHref("urn:bwb:BWBR0004770:id:art9-lid1")).toBeUndefined();
    expect(bronHref("urn:bwb:ref:9f2c1a")).toBeUndefined();
    expect(bronHref("urn:bwb:begrip:belastingschuldige")).toBeUndefined();
  });

  it("weigert een IRI-achtige URL op een vreemde host", () => {
    expect(bronHref("https://evil.example/bwb/BWBR0004770/artikel/9")).toBeUndefined();
  });

  it("weigert een data:-URL en lege invoer → undefined", () => {
    expect(bronHref("data:text/html,<script>alert(1)</script>")).toBeUndefined();
    expect(bronHref("")).toBeUndefined();
    expect(bronHref(undefined)).toBeUndefined();
  });
});

describe("veiligPad", () => {
  const eigen = "https://app.example";

  it("houdt pad en query van een callbackUrl op het eigen origin", () => {
    expect(veiligPad("/projecten/abc?tab=rapport", eigen)).toBe("/projecten/abc?tab=rapport");
  });

  it("werkt met een absolute URL op het eigen origin", () => {
    expect(veiligPad(`${eigen}/beheer`, eigen)).toBe("/beheer");
  });

  it("weigert een sprong naar een andere host", () => {
    expect(veiligPad("https://evil.example/pad", eigen)).toBe("/");
  });

  it("weigert een protocol-relatief pad", () => {
    expect(veiligPad("//evil.example", eigen)).toBe("/");
  });

  it("valt zonder callbackUrl terug op de startpagina", () => {
    expect(veiligPad(null, eigen)).toBe("/");
  });

  // SEC-2: `//evil` zelf is niet het probleem; wat pas na normalisatie met twee slashes begint wel.
  it.each([
    "/.//evil.example",
    "/x/..//evil.example/p?q=1",
    "/%2e//evil.example",
    "/./\\evil.example",
    "/.///evil.example",
    "https://app.example/.//evil.example",
  ])("weigert %s, dat na normalisatie van host wisselt", (invoer) => {
    expect(veiligPad(invoer, eigen)).toBe("/");
  });

  it("geeft nooit een waarde terug die `location.href` laat gooien", () => {
    expect(veiligPad("/\\", eigen)).toBe("/");
  });

  it("laat een dubbele slash midden in een eigen pad staan", () => {
    expect(veiligPad("/a//b?c=1", eigen)).toBe("/a//b?c=1");
  });

  it("levert voor geen enkele combinatie een pad op dat van origin wisselt", () => {
    // Vijf delen is genoeg voor `/.//evil.example`. Eén verzamelde `expect`: per invoer is te traag.
    const fragmenten = ["/", "\\", ".", "..", "%2e", "\t", "@", "evil.example", eigen];
    const mis: string[] = [];
    let invoer = [""];
    for (let lengte = 0; lengte < 5; lengte++) {
      invoer = invoer.flatMap((begin) => fragmenten.map((deel) => begin + deel));
      for (const cb of invoer) {
        const pad = veiligPad(cb, eigen);
        // Tegen een diepere pagina, zoals de login: het resultaat mag niet van de basis afhangen.
        if (!pad.startsWith("/") || new URL(pad, `${eigen}/login/2fa`).origin !== eigen) mis.push(cb);
      }
    }
    expect(mis).toEqual([]);
  });
});
