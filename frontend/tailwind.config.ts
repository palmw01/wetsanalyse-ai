import type { Config } from "tailwindcss";
import plugin from "tailwindcss/plugin";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        paper: "rgb(var(--paper) / <alpha-value>)",
        surface: "rgb(var(--surface) / <alpha-value>)",
        "surface-2": "rgb(var(--surface-2) / <alpha-value>)",
        ink: "rgb(var(--ink) / <alpha-value>)",
        lint: "rgb(var(--lint) / <alpha-value>)",
        muted: "rgb(var(--muted) / <alpha-value>)",
        faint: "rgb(var(--faint) / <alpha-value>)",
        line: "rgb(var(--line) / <alpha-value>)",
        accent: "rgb(var(--accent) / <alpha-value>)",
        "accent-soft": "rgb(var(--accent-soft) / <alpha-value>)",
        link: "rgb(var(--link) / <alpha-value>)",
        communicatiekleur: "rgb(var(--communicatiekleur) / <alpha-value>)",
        gold: "rgb(var(--gold) / <alpha-value>)",
        succes: "rgb(var(--succes) / <alpha-value>)",
        waarschuwing: "rgb(var(--waarschuwing) / <alpha-value>)",
        fout: "rgb(var(--fout) / <alpha-value>)",
        info: "rgb(var(--info) / <alpha-value>)",
        // Aandacht-tinten voor de annotatie-review (🟢🟡🔴).
        "aandacht-groen": {
          bg: "rgb(var(--aandacht-groen-bg) / <alpha-value>)",
          rand: "rgb(var(--aandacht-groen-rand) / <alpha-value>)",
          tekst: "rgb(var(--aandacht-groen-tekst) / <alpha-value>)",
        },
        "aandacht-geel": {
          bg: "rgb(var(--aandacht-geel-bg) / <alpha-value>)",
          rand: "rgb(var(--aandacht-geel-rand) / <alpha-value>)",
          tekst: "rgb(var(--aandacht-geel-tekst) / <alpha-value>)",
        },
        "aandacht-rood": {
          bg: "rgb(var(--aandacht-rood-bg) / <alpha-value>)",
          rand: "rgb(var(--aandacht-rood-rand) / <alpha-value>)",
          tekst: "rgb(var(--aandacht-rood-tekst) / <alpha-value>)",
        },
      },
      boxShadow: {
        zacht: "var(--schaduw-zacht)",
        kaart: "var(--schaduw-kaart)",
      },
      fontFamily: {
        display: ["var(--font-sans)", "system-ui", "sans-serif"],
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      // De tekstmaten buiten de schaal van Tailwind (generieke componenten, 15 nov 2026,
      // docs/architectuur/plan-generieke-componenten.md §11). Zonder regelhoogte, zoals de losse waarden die ze
      // vervangen: de regelhoogte komt van de plek (leading-*). Geen text-[..px] meer in de app (app/tokens.test.ts).
      fontSize: {
        // 10px: tellers in een badge, kleine meta in de graaf.
        "3xs": "0.625rem",
        // 11px: metaregels, kleine labels in de graaf en de inspector.
        "2xs": "0.6875rem",
        // 13px: de toelichting onder een instelling, de rondleiding, het commandomenu.
        meta: "0.8125rem",
        // 15px: de leestekst van een antwoord en de vraagkaart.
        lees: "0.9375rem",
        // Het getal op een teller.
        teller: "1.65rem",
      },
      borderRadius: {
        // Rijkshuisstijl: formulierveld ≈ 5% van de hoogte. Knoppen en kaarten delen `kaart` (spoor K).
        field: "3px",
        // Een compacte knop (sm, 32px): dezelfde vorm als Nieuw gesprek, op zijn hoogte – 14px zou daar een pil worden.
        knop: "10px",
        // Een rijactie (xs, 24px): dezelfde rechthoek, kleiner (5 nov 2026: een pil is een label, een rechthoek een knop).
        "knop-xs": "6px",
        // Modern jasje: rondere kaarten/bubbels (Claude-achtig) náást de RH-knopradius.
        kaart: "14px",
        bubbel: "16px",
        // Vormelement: één grote afgeronde hoek als signatuur (RH-radius-stap).
        vorm: "32px",
        // De vraagkaart en de bronselectiekaart in het gesprek (activiteit 1, spoor J).
        vraag: "24px",
      },
      maxWidth: {
        prose: "72ch",
      },
      backgroundImage: {
        // De glans over de lopende stap van het denkproces (zoals Claude): een lichtere band die door de tekst schuift.
        glans: "linear-gradient(90deg, rgb(var(--muted)) 0%, rgb(var(--muted)) 40%, rgb(var(--muted) / 0.35) 50%, rgb(var(--muted)) 60%, rgb(var(--muted)) 100%)",
      },
      keyframes: {
        glans: {
          "0%": { backgroundPosition: "100% 0" },
          "100%": { backgroundPosition: "0% 0" },
        },
        rise: {
          "0%": { opacity: "0", transform: "translateY(8px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        // Verschijnen na een kort moment: een laadstand die er maar even is, flitst dan niet.
        verschijn: {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
        // De onbepaalde stand van `Meter`: een blok dat door de baan schuift.
        onbepaald: {
          "0%": { transform: "translateX(-100%)" },
          "100%": { transform: "translateX(300%)" },
        },
      },
      animation: {
        rise: "rise 0.5s cubic-bezier(0.16, 1, 0.3, 1) both",
        glans: "glans 2s linear infinite",
        onbepaald: "onbepaald 1.4s ease-in-out infinite",
        verschijn: "verschijn 0.2s ease-out 0.25s both",
      },
    },
  },
  plugins: [
    // `coarse:` richt zich op aanraakbediening. Daarmee kunnen knoppen en velden compact zijn met
    // een muis (40px) en toch de 44–48px raakvlakgrootte houden op touch, waar die eis vandaan komt.
    // Tailwind 3.4 heeft hier nog geen ingebouwde variant voor; die komt pas in v4.
    plugin(({ addVariant }) => {
      addVariant("coarse", "@media (pointer: coarse)");
    }),
  ],
};

export default config;
