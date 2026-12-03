import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
// @ts-expect-error - een .mjs-script zonder types
import { zonderCommentaar } from "../scripts/svgCommentaar.mjs";

describe("zonderCommentaar (genereer-iconen)", () => {
  it("haalt commentaar met de witruimte erna weg, zoals de oude regex bij het merk", () => {
    const svg = readFileSync(new URL("../merk/lex-merk.svg", import.meta.url), "utf8");
    expect(zonderCommentaar(svg)).toBe(svg.replace(/<!--[\s\S]*?-->\s*/g, ""));
    expect(zonderCommentaar("<svg><!-- a -->\n  <g/></svg>")).toBe("<svg><g/></svg>");
  });

  it("laat geen nieuw commentaar achter dat uit de resten ontstaat", () => {
    expect(zonderCommentaar("a<!-<!---->-->b")).not.toContain("<!--");
  });

  it("een commentaar dat niet sluit, loopt tot het einde", () => {
    expect(zonderCommentaar("a<!-- open")).toBe("a");
    expect(zonderCommentaar("zonder")).toBe("zonder");
  });
});
