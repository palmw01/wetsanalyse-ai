// Gegenereerd uit .claude/skills/wetsanalyse/relaties.json; niet handmatig bewerken.
// Draai tools/graph-qa/scripts/genereer_jas_relaties.py (ADR-011).

export type RelatiePaar = { van: string; naar: string; van_subtype?: string; naar_subtype?: string };

export type RelatieType = {
  leesvorm: string;
  invers: string;
  van: readonly string[];
  naar: readonly string[];
  paren: readonly RelatiePaar[];
  drager: "van" | "naar";
  volgorde: boolean;
  tekstueel: boolean;
  eindpunt_bron: boolean;
  methodisch: boolean;
  bron: readonly string[];
};

export const CATALOGUS_VERSIE = "df09c61ceb62";

/** De pseudoklasse van een eindpunt dat een hele bepaling is (soort bron, M-1-1). */
export const BRON = "Bron";

export const RELATIETYPEN: Record<string, RelatieType> = {
  "beeindigt": {
    "leesvorm": "beëindigt",
    "invers": "eindigt door",
    "van": [
      "Rechtsfeit"
    ],
    "naar": [
      "Rechtsbetrekking"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:53",
      "M01",
      "M05"
    ]
  },
  "betrokken_object": {
    "leesvorm": "staat in relatie tot",
    "invers": "heeft als betrokkene",
    "van": [
      "Rechtssubject"
    ],
    "naar": [
      "Rechtsobject"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "M01"
    ]
  },
  "bevoegde": {
    "leesvorm": "is bevoegd tot",
    "invers": "komt toe aan",
    "van": [
      "Rechtssubject"
    ],
    "naar": [
      "Delegatiebevoegdheid en delegatie-invulling"
    ],
    "paren": [],
    "drager": "naar",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:125",
      "M01"
    ]
  },
  "creeert": {
    "leesvorm": "creëert",
    "invers": "ontstaat door",
    "van": [
      "Rechtsfeit"
    ],
    "naar": [
      "Rechtsbetrekking"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:53",
      "M01",
      "M05"
    ]
  },
  "definieert": {
    "leesvorm": "definieert",
    "invers": "wordt gedefinieerd in",
    "van": [
      "Brondefinitie"
    ],
    "naar": [
      "Rechtssubject",
      "Rechtsobject",
      "Rechtsbetrekking",
      "Rechtsfeit",
      "Variabele en variabelewaarde",
      "Parameter en parameterwaarde",
      "Tijdsaanduiding",
      "Plaatsaanduiding"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:134",
      "M01"
    ]
  },
  "delegatie_over": {
    "leesvorm": "delegeert over",
    "invers": "wordt nader geregeld door",
    "van": [
      "Delegatiebevoegdheid en delegatie-invulling"
    ],
    "naar": [
      "Rechtsbetrekking",
      "Rechtsfeit",
      "Afleidingsregel"
    ],
    "paren": [],
    "drager": "naar",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:125",
      "M01"
    ]
  },
  "invoer": {
    "leesvorm": "is invoer van",
    "invers": "gebruikt als invoer",
    "van": [
      "Variabele en variabelewaarde",
      "Parameter en parameterwaarde",
      "Voorwaarde",
      "Tijdsaanduiding",
      "Rechtssubject",
      "Rechtsobject",
      "Rechtsbetrekking"
    ],
    "naar": [
      "Afleidingsregel",
      "Voorwaarde"
    ],
    "paren": [],
    "drager": "naar",
    "volgorde": true,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:71",
      "H2:62",
      "M01",
      "M05",
      "M06"
    ]
  },
  "kenmerk": {
    "leesvorm": "is kenmerk van",
    "invers": "heeft als kenmerk",
    "van": [
      "Variabele en variabelewaarde"
    ],
    "naar": [
      "Rechtssubject",
      "Rechtsobject",
      "Rechtsbetrekking",
      "Rechtsfeit"
    ],
    "paren": [],
    "drager": "naar",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:80",
      "M01"
    ]
  },
  "onderdeel": {
    "leesvorm": "bevat",
    "invers": "is onderdeel van",
    "van": [
      "Rechtsobject"
    ],
    "naar": [
      "Rechtsobject"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": false,
    "bron": [
      "M06",
      "P18"
    ]
  },
  "operand": {
    "leesvorm": "is operand van",
    "invers": "heeft als operand",
    "van": [
      "Variabele en variabelewaarde",
      "Parameter en parameterwaarde",
      "Voorwaarde",
      "Tijdsaanduiding",
      "Rechtssubject",
      "Rechtsobject",
      "Operator"
    ],
    "naar": [
      "Operator"
    ],
    "paren": [],
    "drager": "naar",
    "volgorde": true,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:62",
      "H2:98",
      "M01"
    ]
  },
  "operator_in": {
    "leesvorm": "is operator in",
    "invers": "gebruikt operator",
    "van": [
      "Operator"
    ],
    "naar": [
      "Voorwaarde",
      "Afleidingsregel"
    ],
    "paren": [],
    "drager": "naar",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:62",
      "H2:98",
      "M01"
    ]
  },
  "plaats": {
    "leesvorm": "heeft als plaatsaanduiding",
    "invers": "is plaatsaanduiding van",
    "van": [
      "Rechtsbetrekking",
      "Rechtsfeit",
      "Afleidingsregel",
      "Variabele en variabelewaarde",
      "Parameter en parameterwaarde"
    ],
    "naar": [
      "Plaatsaanduiding"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:116",
      "M01"
    ]
  },
  "plichthebbende": {
    "leesvorm": "is plichthebbende van",
    "invers": "heeft als plichthebbende",
    "van": [
      "Rechtssubject"
    ],
    "naar": [
      "Rechtsbetrekking"
    ],
    "paren": [],
    "drager": "naar",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:44",
      "M01",
      "M02",
      "M05"
    ]
  },
  "rechthebbende": {
    "leesvorm": "is rechthebbende van",
    "invers": "heeft als rechthebbende",
    "van": [
      "Rechtssubject"
    ],
    "naar": [
      "Rechtsbetrekking"
    ],
    "paren": [],
    "drager": "naar",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:44",
      "M01",
      "M02",
      "M05"
    ]
  },
  "tijd": {
    "leesvorm": "heeft als tijdsaanduiding",
    "invers": "is tijdsaanduiding van",
    "van": [
      "Rechtsbetrekking",
      "Rechtsfeit",
      "Afleidingsregel",
      "Variabele en variabelewaarde",
      "Parameter en parameterwaarde"
    ],
    "naar": [
      "Tijdsaanduiding"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:107",
      "M01"
    ]
  },
  "toepassing": {
    "leesvorm": "vindt toepassing op",
    "invers": "past toe",
    "van": [
      "Afleidingsregel"
    ],
    "naar": [
      "Rechtsbetrekking",
      "Rechtsfeit",
      "Afleidingsregel"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": true,
    "eindpunt_bron": true,
    "methodisch": false,
    "bron": [
      "P06",
      "P18"
    ]
  },
  "uitvoer": {
    "leesvorm": "levert op",
    "invers": "is uitvoer van",
    "van": [
      "Afleidingsregel"
    ],
    "naar": [
      "Variabele en variabelewaarde",
      "Rechtssubject",
      "Rechtsobject",
      "Tijdsaanduiding"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:71",
      "M01",
      "M05"
    ]
  },
  "uitzondering_op": {
    "leesvorm": "maakt een uitzondering op",
    "invers": "kent een uitzondering in",
    "van": [
      "Afleidingsregel",
      "Rechtsbetrekking",
      "Voorwaarde"
    ],
    "naar": [
      "Afleidingsregel",
      "Rechtsbetrekking"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": true,
    "eindpunt_bron": true,
    "methodisch": false,
    "bron": [
      "H2:62",
      "P06",
      "P18"
    ]
  },
  "verricht": {
    "leesvorm": "verricht",
    "invers": "wordt verricht door",
    "van": [
      "Rechtssubject"
    ],
    "naar": [
      "Rechtsfeit"
    ],
    "paren": [],
    "drager": "naar",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:53",
      "M01",
      "M05"
    ]
  },
  "voorwaarde": {
    "leesvorm": "geldt onder voorwaarde",
    "invers": "is voorwaarde voor",
    "van": [
      "Rechtsbetrekking",
      "Rechtsfeit",
      "Rechtssubject",
      "Rechtsobject",
      "Afleidingsregel"
    ],
    "naar": [
      "Voorwaarde"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:62",
      "M01",
      "M02",
      "M06"
    ]
  },
  "voorwerp": {
    "leesvorm": "heeft als voorwerp",
    "invers": "is voorwerp van",
    "van": [
      "Rechtsbetrekking",
      "Rechtsfeit"
    ],
    "naar": [
      "Rechtsobject"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:35",
      "M01",
      "M02"
    ]
  },
  "waarde": {
    "leesvorm": "is waarde van",
    "invers": "heeft als waarde",
    "van": [
      "Variabele en variabelewaarde",
      "Parameter en parameterwaarde"
    ],
    "naar": [
      "Variabele en variabelewaarde",
      "Parameter en parameterwaarde"
    ],
    "paren": [
      {
        "van": "Variabele en variabelewaarde",
        "van_subtype": "variabelewaarde",
        "naar": "Variabele en variabelewaarde"
      },
      {
        "van": "Parameter en parameterwaarde",
        "van_subtype": "parameterwaarde",
        "naar": "Parameter en parameterwaarde"
      }
    ],
    "drager": "naar",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:80",
      "H2:89",
      "M01"
    ]
  },
  "wijzigt": {
    "leesvorm": "wijzigt",
    "invers": "wordt gewijzigd door",
    "van": [
      "Rechtsfeit"
    ],
    "naar": [
      "Rechtsbetrekking"
    ],
    "paren": [],
    "drager": "van",
    "volgorde": false,
    "tekstueel": false,
    "eindpunt_bron": false,
    "methodisch": true,
    "bron": [
      "H2:53",
      "M01",
      "M05"
    ]
  }
};

export const CENTRALE_KLASSEN: readonly string[] = [
  "Rechtsbetrekking",
  "Rechtsfeit",
  "Afleidingsregel",
  "Voorwaarde"
];

export const IMPLICIET_TOEGESTAAN: readonly string[] = [
  "Rechtssubject"
];

/** klasse → subtype → de klasse die zij verbijzondert en haar subtype daar (H2:107, M01 h.4 §12). */
export const VERBIJZONDERINGEN: Record<string, Record<string, { klasse: string; subtype: string; bron: readonly string[] }>> = {
  "Tijdsaanduiding": {
    "verbijzondert parameter": {
      "klasse": "Parameter en parameterwaarde",
      "subtype": "parameter",
      "bron": [
        "H2:107",
        "M01"
      ]
    },
    "verbijzondert variabele": {
      "klasse": "Variabele en variabelewaarde",
      "subtype": "variabele",
      "bron": [
        "H2:107",
        "M01"
      ]
    }
  },
  "Plaatsaanduiding": {
    "verbijzondert parameter": {
      "klasse": "Parameter en parameterwaarde",
      "subtype": "parameter",
      "bron": [
        "H2:116",
        "M01"
      ]
    },
    "verbijzondert variabele": {
      "klasse": "Variabele en variabelewaarde",
      "subtype": "variabele",
      "bron": [
        "H2:116",
        "M01"
      ]
    }
  }
};

export type VerwachteRelatie = { rol: string; typen: readonly string[]; richting: "in" | "uit"; subtypen: readonly string[]; altijd: boolean; bron: readonly string[] };

/** klasse → wat de methode aan relaties verwacht (wanneer een diagram sluitend is; relaties.md). */
export const VERWACHT: Record<string, readonly VerwachteRelatie[]> = {
  "Rechtsbetrekking": [
    {
      "rol": "rechthebbende",
      "typen": [
        "rechthebbende"
      ],
      "richting": "in",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §3",
        "M02 p. 34",
        "H2:44"
      ]
    },
    {
      "rol": "plichthebbende",
      "typen": [
        "plichthebbende"
      ],
      "richting": "in",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §3",
        "M02 p. 34",
        "H2:44"
      ]
    },
    {
      "rol": "voorwerp",
      "typen": [
        "voorwerp"
      ],
      "richting": "uit",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §3",
        "M02 p. 34"
      ]
    },
    {
      "rol": "het rechtsfeit waardoor zij ontstaat, wijzigt of eindigt",
      "typen": [
        "creeert",
        "wijzigt",
        "beeindigt"
      ],
      "richting": "in",
      "subtypen": [],
      "altijd": false,
      "bron": [
        "M01 h.4 §3",
        "M02 p. 33"
      ]
    }
  ],
  "Rechtsfeit": [
    {
      "rol": "de rechtsbetrekking die het creëert, wijzigt of beëindigt",
      "typen": [
        "creeert",
        "wijzigt",
        "beeindigt"
      ],
      "richting": "uit",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §4"
      ]
    },
    {
      "rol": "voorwerp",
      "typen": [
        "voorwerp"
      ],
      "richting": "uit",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §4"
      ]
    },
    {
      "rol": "tijdstip of periode",
      "typen": [
        "tijd"
      ],
      "richting": "uit",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §4"
      ]
    },
    {
      "rol": "wie het verricht (bij een handeling)",
      "typen": [
        "verricht"
      ],
      "richting": "in",
      "subtypen": [],
      "altijd": false,
      "bron": [
        "M01 h.4 §4"
      ]
    }
  ],
  "Afleidingsregel": [
    {
      "rol": "uitvoer",
      "typen": [
        "uitvoer"
      ],
      "richting": "uit",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §6",
        "H2:71"
      ]
    },
    {
      "rol": "invoer",
      "typen": [
        "invoer"
      ],
      "richting": "in",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §6",
        "H2:71"
      ]
    }
  ],
  "Voorwaarde": [
    {
      "rol": "de drager waarvoor zij geldt",
      "typen": [
        "voorwaarde"
      ],
      "richting": "in",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §5",
        "M02 p. 34"
      ]
    },
    {
      "rol": "wat zij toetst",
      "typen": [
        "invoer"
      ],
      "richting": "in",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M02 p. 33",
        "H2:62"
      ]
    }
  ],
  "Variabele en variabelewaarde": [
    {
      "rol": "waarvan zij een kenmerk is",
      "typen": [
        "kenmerk"
      ],
      "richting": "uit",
      "subtypen": [
        "variabele"
      ],
      "altijd": true,
      "bron": [
        "M01 h.4 §7–8",
        "H2:80"
      ]
    },
    {
      "rol": "de variabele waarvan zij een waarde is",
      "typen": [
        "waarde"
      ],
      "richting": "uit",
      "subtypen": [
        "variabelewaarde"
      ],
      "altijd": true,
      "bron": [
        "M01 h.4 §7–8"
      ]
    }
  ],
  "Parameter en parameterwaarde": [
    {
      "rol": "de parameter waarvan zij een waarde is",
      "typen": [
        "waarde"
      ],
      "richting": "uit",
      "subtypen": [
        "parameterwaarde"
      ],
      "altijd": true,
      "bron": [
        "M01 h.4 §9–10"
      ]
    }
  ],
  "Operator": [
    {
      "rol": "de regel of voorwaarde waarin zij werkt",
      "typen": [
        "operator_in"
      ],
      "richting": "uit",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §11"
      ]
    },
    {
      "rol": "operanden",
      "typen": [
        "operand"
      ],
      "richting": "in",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §11",
        "H2:98"
      ]
    }
  ],
  "Delegatiebevoegdheid en delegatie-invulling": [
    {
      "rol": "wie bevoegd is",
      "typen": [
        "bevoegde"
      ],
      "richting": "in",
      "subtypen": [
        "delegatiebevoegdheid"
      ],
      "altijd": true,
      "bron": [
        "M01 h.4 §14–15"
      ]
    }
  ],
  "Brondefinitie": [
    {
      "rol": "wat zij definieert",
      "typen": [
        "definieert"
      ],
      "richting": "uit",
      "subtypen": [],
      "altijd": true,
      "bron": [
        "M01 h.4 §16"
      ]
    }
  ]
};

/** De klassen waarvan een markering de relaties mag aangaan: haar eigen klasse, en bij een verbijzondering ook de klasse
 * die zij verbijzondert, met het subtype dat zij daar heeft (zoals `als_klassen` in de api). */
export function alsKlassen(klasse: string, subtype = ""): [string, string][] {
  const v = VERBIJZONDERINGEN[klasse]?.[subtype];
  return v ? [[klasse, subtype], [v.klasse, v.subtype]] : [[klasse, subtype]];
}

function past(t: RelatieType, vanKlasse: string, naarKlasse: string, vanSubtype: string, naarSubtype: string): boolean {
  if (t.paren.length) {
    return t.paren.some((p) => p.van === vanKlasse && p.naar === naarKlasse
      && (p.van_subtype ?? vanSubtype) === vanSubtype && (p.naar_subtype ?? naarSubtype) === naarSubtype);
  }
  return t.van.includes(vanKlasse) && t.naar.includes(naarKlasse);
}

/** Past dit klassenpaar bij het type? Bij een type met `paren` telt alleen een paar uit die lijst, en een paar dat een
 * subtype noemt eist dat subtype; anders telt elke klasse aan beide kanten. Een kant met een verbijzondering telt ook als
 * de klasse die zij verbijzondert (zoals `toegestaan` in de api). */
export function toegestaan(code: string, vanKlasse: string, naarKlasse: string, vanSubtype = "", naarSubtype = ""): boolean {
  const t = RELATIETYPEN[code];
  if (!t || vanKlasse === BRON) return false;
  if (naarKlasse === BRON) return t.eindpunt_bron && alsKlassen(vanKlasse, vanSubtype).some(([k]) => t.van.includes(k));
  return alsKlassen(vanKlasse, vanSubtype).some(([vk, vs]) =>
    alsKlassen(naarKlasse, naarSubtype).some(([nk, ns]) => past(t, vk, nk, vs, ns)));
}

/** De typen die tussen deze twee klassen passen, in deze richting: de keuzelijst bij *Verbind met…*. */
export function typenTussen(vanKlasse: string, naarKlasse: string, vanSubtype = "", naarSubtype = ""): string[] {
  return Object.keys(RELATIETYPEN).filter((code) => toegestaan(code, vanKlasse, naarKlasse, vanSubtype, naarSubtype));
}
