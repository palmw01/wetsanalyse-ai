"""Bovengrenzen voor getallen uit een verzoek die de database in gaan.

Pydantic en FastAPI nemen elk geheel getal aan, hoe groot ook. Komt het daarna in een `Integer`-kolom (int4 op Postgres)
of als `OFFSET` in een query, dan weigert de driver het pas daar (`OverflowError`, `DataError`) en krijgt de aanroeper een
500 in plaats van een 422. Eén grens, op de kleinste plek waar zo'n getal landt (review api ronde 2, 29 nov 2026).
"""

#: De grootste waarde in een `Integer`-kolom (int4 op Postgres), en ruim genoeg voor een offset of paginanummer.
INT4_MAX = 2**31 - 1
