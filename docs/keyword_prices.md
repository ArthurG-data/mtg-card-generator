# What does a classic keyword cost?

**It depends on the creature.** Flying costs about 0.5 power and toughness (P+T) on a two-drop and 1.5 on a five-drop. The budget used to charge the same for both. Letting prices change with mana cost removes 9% of the forecast error on recent creatures with a keyword.

![Price of six keywords by mana cost](distributions/keyword-curves.png)

| P+T given up in 2026 | 2 mana | 5 mana | Change per mana, 90% range |
|---|---:|---:|---|
| Double strike | 1.2 | 3.2 | +0.65, +0.22 to +0.89 |
| Lifelink | 0.2 | 1.3 | +0.35, +0.18 to +0.60 |
| Flying | 0.5 | 1.5 | +0.33, +0.28 to +0.38 |
| Flash | 0.0 | 0.9 | +0.28, +0.18 to +0.42 |
| First strike | 0.4 | 1.1 | +0.24, +0.14 to +0.33 |
| Haste | 0.3 | 0.6 | +0.08, 0.00 to +0.16 |
| Prowess | 0.4 | 0.6 | +0.07, −0.16 to +0.28 |
| Deathtouch | 0.7 | 0.8 | +0.01, −0.10 to +0.17 |
| Reach | −0.1 | −0.1 | −0.03, −0.17 to +0.09 |
| Vigilance | 0.1 | −0.1 | −0.07, −0.14 to +0.02 |
| Menace | 0.2 | −0.1 | −0.12, −0.27 to +0.01 |
| Hexproof | 1.4 | 0.9 | −0.16, −0.38 to +0.08 |
| Trample | −0.2 | −0.7 | −0.16, −0.29 to −0.04 |

These prices compare a creature with one that differs only in the keyword. Budgets also charge a shared part for having any ability at all.

A negative price does not mean that trample is bad. Designers put it on large creatures. A budget never pays a card for such a keyword.

Defender is the exception, because it is a drawback. It gives back 1.0 at two mana and 0.4 at five. It can no longer cost anything, which the earlier version allowed from four mana up.

## Does it forecast better?

![Error removed by group and period](distributions/keyword-accuracy.png)

| Error removed | Creatures | |
|---|---:|---|
| With a keyword, 2010–19, used to choose | 997 | 7.0%, range 4.5% to 9.4% |
| With a keyword, 2020 to June 2025 | 930 | 8.6%, range 5.7% to 11.3% |
| All creatures, 2020 to June 2025 | 2,317 | 3.5%, range 2.3% to 4.7% |
| `EOE`, `SPM` and `TLA`, with a keyword | 71 | 3.7% |
| `EOE`, `SPM` and `TLA`, all | 189 | 1.8% |

The three sets give weaker support. `TLA` improved by 4.0%, `EOE` by 0.2% and `SPM` got 3.1% worse. They were scored after the change was committed in `c1d4574`, but earlier studies had already opened them. No other reserved set was opened.

Finished simple cards also improved. Their error (mean CRPS) fell from 0.54 to 0.52 since 2020, and from 0.53 to 0.42 for cards with two abilities.

A straight line was as good as the curved shapes I tried, so the model uses one.

## In generated sets

![Flying in generated sets beside printed cards](distributions/keyword-flying.png)

| P+T given up by flyers | 1 to 3 mana | 4 to 6 mana |
|---|---:|---:|
| Printed, 2024 to June 2025 | 0.74 | 1.36 |
| Usual method | 0.51 | 0.56 |
| Budget, one flat price | 0.98 | 1.09 |
| Budget, price by mana | 0.66 | 1.47 |

`--creature-budget` now uses the new prices. It is still off by default, and default sets are unchanged. Averaged over all creatures, the new bodies are about as close to printed ones as before.

## Which keywords count as classic?

![Keywords by how they are printed](distributions/keyword-kinds.png)

The database table `card_catalog.keywords_ref` lists the keywords of every card. It agrees with the pinned catalogue on 8,195 of 8,196 creatures. `data/keywords_v1.json` keeps a summary, so nothing here needs the database.

- **Plain keywords** always do the same thing. The 14 priced here cover 84% of plain uses.
- **Keywords with a level or a cost**, such as `toxic 2` or `ward {2}`, need a price that is a function of that number. They are left for later. Ward shows why: 20 of its 32 uses cost `{2}`, so other levels have almost no evidence.
- **Twelve more plain keywords**, such as infect and changeling, were tested. They helped a little on the 136 creatures from 2010–19 that have one. Only 52 have been printed since 2020 and the generator never writes them, so they are not priced.

Checking against the table also found 36 creatures whose keyword was missed, because it shares a line with another one, as in `flying, protection from red`. They are now read correctly.

## Limits

- These are averages over printed cards. They show what designers did, not what a keyword is worth in play.
- Double strike, hexproof and prowess have fewer than 40 cards each.
- Prices do not yet depend on power or toughness, or on which keywords are combined.

Rebuild with `python scripts/audit_keywords.py --rebuild --graphs docs/distributions`.
