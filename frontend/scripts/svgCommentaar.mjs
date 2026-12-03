// Commentaar uit een SVG halen, voor `genereer-iconen.mjs`. Apart zodat het een test heeft (lib/svgCommentaar.test.ts).

/** Eén doorgang: het commentaar (met de witruimte erna) uit de SVG. */
function commentaarEruit(svg) {
  let uit = "";
  let i = 0;
  for (let open = svg.indexOf("<!--"); open !== -1; open = svg.indexOf("<!--", i)) {
    uit += svg.slice(i, open);
    const dicht = svg.indexOf("-->", open + 4);
    if (dicht === -1) return uit; // een commentaar dat niet sluit: de rest is commentaar
    i = dicht + 3;
    while (i < svg.length && /\s/.test(svg[i])) i++;
  }
  return uit + svg.slice(i);
}

/** Herhaalt tot er niets meer verandert: weghalen kan uit de resten een nieuw `<!--` vormen
 *  (CodeQL js/incomplete-multi-character-sanitization). */
export function zonderCommentaar(svg) {
  for (let vorige = null; vorige !== svg; ) [vorige, svg] = [svg, commentaarEruit(svg)];
  return svg;
}
