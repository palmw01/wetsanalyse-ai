/** Wachten op een toestand in plaats van op tijd, voor de browserscripts.
 *
 * De browserregressie draait in de poort met `next dev`, twee preloads (dekking en axe) en vier shards naast elkaar.
 * Wat lokaal binnen 50 ms klaar is, duurt daar soms een seconde. Een vaste `waitForTimeout` raadt dus; deze helpers
 * wachten tot de pagina zegt dat het zover is. De haperingen waaruit ze komen (inventaris poortruns nov–dec 2026):
 *
 * - **Even twee exemplaren.** Tijdens een overgang (een paneel dat sluit, een lijst die opnieuw rendert) staat een
 *   element kort dubbel in de DOM, vaak allebei nog verborgen. `locator.waitFor()` faalt dan meteen op de strikte modus
 *   in plaats van te wachten. `enkel()` wacht tot er precies één zichtbaar is.
 * - **Enter vóór de gekozen regel.** Na `fill("/con")` stond de juiste regel soms nog niet gemarkeerd in het
 *   commandomenu; Enter deed dan iets anders. `voerCommandoUit()` wacht tot de regel gekozen is.
 * - **Pollen met een eigen lus.** `for (i < 100) waitForTimeout(50)` herhaalde zich in elk script, met telkens een
 *   andere grens en geen bericht. `totDat()` is dezelfde lus, één keer, met een time-out die zegt waar hij op wachtte.
 */

/** Wacht tot `voorwaarde()` waar (truthy) is en geef die waarde terug. Faalt na `timeout` ms met `bericht`. */
export async function totDat(voorwaarde, { timeout = 10_000, stap = 50, bericht = "de voorwaarde" } = {}) {
  const tot = Date.now() + timeout;
  let laatste;
  for (;;) {
    laatste = await voorwaarde();
    if (laatste) return laatste;
    if (Date.now() >= tot) break;
    await new Promise((r) => setTimeout(r, stap));
  }
  throw new Error(`Na ${timeout} ms nog niet: ${bericht} (laatste waarde: ${JSON.stringify(laatste)})`);
}

/** Wacht tot de locator precies één zichtbaar element vindt, en geef de locator van dat element terug.
 *
 * Een kortstondig tweede (of verborgen) exemplaar tijdens een overgang laat `waitFor()` meteen falen op de strikte
 * modus; hier telt alleen wat zichtbaar is, en blijven er twee zichtbaar, dan faalt hij pas na `timeout`. */
export async function enkel(locator, { timeout = 30_000 } = {}) {
  const zichtbaar = locator.filter({ visible: true });
  await totDat(async () => (await zichtbaar.count()) === 1, { timeout, bericht: `precies één zichtbaar: ${locator}` });
  return zichtbaar;
}

/** Typ een commando in het invoerveld, wacht tot het commandomenu het als gekozen regel toont, en druk op Enter.
 *  `typ` is wat er in het veld komt (standaard het commando zelf, bijvoorbeeld `"/con"` voor `/context`). */
export async function voerCommandoUit(veld, commando, { typ = commando, timeout = 10_000 } = {}) {
  await veld.fill(typ);
  const gekozen = veld.page().locator(`[data-commandomenu] [role="option"][aria-selected="true"][data-commando="${commando}"]`);
  await gekozen.waitFor({ timeout });
  // De regel staat er; ook het veld wijst hem aan (`aria-activedescendant`), anders handelt Enter iets anders af.
  const id = await gekozen.getAttribute("id");
  await totDat(async () => (await veld.getAttribute("aria-activedescendant")) === id,
    { timeout, bericht: `het veld wijst ${commando} aan` });
  await veld.press("Enter");
}
