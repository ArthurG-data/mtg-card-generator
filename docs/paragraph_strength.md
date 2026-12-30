# Can drawn paragraphs be kept within the creature's price?

## Plan

Follow-up to the [study of listed effects](listed_effects.md). Its "wider" draw writes paragraphs with a listed effect from print, with sound composed triggers, defined artifact tokens and backing off to a part. It prefers a paragraph printed within one mana value of the card and takes another when none is. Nothing stops a four-mana or five-mana ability from landing on a one-mana creature, and nothing checks that the fixed `color_power_v2` price can pay for the text with a legal body. This study compares bounding by printed mana value, pricing under the fixed `color_power_v2` model, and combining both. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

What was seen before this plan, on the 2,985 printed creatures of 2016 to 2023 and the fit drafts of seeds 481–520 only (nothing was run on seeds 761–840):

- On 2016 to 2023 print, expected mana value at a 1/1 body under the fixed `color_power_v2` model exceeds the card's mana value by more than 0.50 on 3.5 of 100 creatures, by more than 0.75 on 1.3 (99th percentile +0.79) and by more than 1.00 on 0.4. At the card's actual starting body, 2.0 of 100 exceed +1.00 (99th percentile +1.07).
- On the 40 fit drafts (3,939 creatures; 1,780 with a listed effect; 2,010 listed paragraphs), "wider" rewrites 1,697 paragraphs. Of those, 233 come from more than one mana value away in print: 55 strictly above `mv + 1` (such as "When this creature enters, it deals 2 damage to any target." on a one-mana creature, or "{T}: Create a Treasure token." on a two-mana one) and 178 strictly below `mv - 1` (cheap abilities on five-mana or larger creatures).
- Composed triggers currently carry only their clause's printed mana value; 120 of 1,978 composed entries have a lead whose minimum printed mana value exceeds the clause's.
- At a 1/1 body, 185 of the 1,697 paragraphs "wider" writes produce a card with `E[mv | 1/1] - mv > 0.50`, 97 exceed `+0.75` and 50 exceed `+1.00`. Across all 1,780 listed-effect creatures (including those left in the generator's wording), 5.45 of 100 exceed `+0.75` and 2.64 exceed `+1.00` at 1/1; after `ColorBudget` redraws bodies, 8.15 of 100 exceed `+1.00` at their actual starting body (against 9.21 in the paired draw and 2.0 in 2016–2023 print).
- Eleven policies were checked without redrawing bodies on seeds 481–520 against 2016–2023 print:
  - Requiring `|p.mv - mv| <= 1` (`near`) drops 210 rewrites, shifts abilities for a cost down by 2.1 creatures per 100 and triggers on entering up by 1.4 (mostly by rejecting cheap abilities on large creatures), and still writes 164 paragraphs above `+0.50` and 43 above `+1.00` at 1/1 (such as a one-mana creature with Trample and "When this creature enters, draw a card.").
  - Pricing alone (`E[mv | 1/1] <= mv + 0.50` or `+0.75`) eliminates model-overpriced rewrites, but leaves 31 to 41 rewrites printed above `mv + 1` where neighbor averaging prices rare high-mana triggers low (such as a five-mana attack-damage trigger on a one-mana creature, or a seven-mana token activation on a two-mana creature).
  - Combining a one-sided printed mana-value ceiling (`p.mv <= mv + 1`, with composed `mv = max(clause_mv, min_lead_mv)`) and the `color_power_v2` price ceiling at `+0.75` (`bounded`) eliminates both `min_mv > mv + 1` (0 of 1,573 rewrites) and `E[mv | 1/1] - mv > 0.75` (0 of 1,573), keeps 1,573 of 1,697 rewrites, moves no common kind by more than 0.6 from "wider" (triggers on entering −0.5, abilities for a cost +0.2), and lowers all-listed creatures above `+0.75` from 5.45 to 3.60 per 100 (−1.85, −2.35 to −1.40) and above `+1.00` from 2.64 to 1.74 (−0.90, −1.38 to −0.41). Reading the twelve highest-priced rewritten cards showed no broken designs.
  - A rescue fallback that replaced overpriced generator paragraphs with another timing was dropped because it shifted triggers on entering (−1.5) and abilities for a cost (+1.6) too far from print.
- Seventeen distinct paragraphs in the merged and listed banks have a lower-case cost word after a comma before `: ` (such as `{1}, sacrifice another creature:`). Capitalizing cost words after a comma changes zero readings or model features and is included in the new variants while leaving "paired" and "wider" unchanged.

1. **Composed mana value and cost casing.** Give each composed trigger `mv = max(clause.mv, min_lead_mv)`, where `min_lead_mv` is the lowest printed mana value of any kept paragraph with that lead and timing. Capitalize words after `, ` inside the cost before `: ` via an opt-in flag so earlier audits stay identical.
2. **Exact card-level pricing under the fixed `color_power_v2` model.** Fit the `color_power_v2` stages once on `training_rows()` with `year < 2024` (verified to match `models.mana_layers.forecast(COLOR_POWER, ...)` to `< 1e-12`). For a creature and a candidate paragraph replacing row `i`, compute the card's expected mana value at a starting body of `1/1`, keeping the creature's cost, rarity, types, keywords and other paragraphs intact.
3. **Five variants on identical drafts, no new weights.**
   - `paired`: the confirmed paired draw (reference for the listed-effects census rule).
   - `wider`: the baseline of the third test of [listed_effects.md](listed_effects.md), unchanged.
   - `near`: `wider` with step 1, requiring `|p.mv - mv| <= 1` before picking a kept paragraph or part.
   - `priced`: `wider` with steps 1–2, requiring `E[mv | 1/1, trial] <= card_mv + 0.75` before picking a kept paragraph or part (no hard printed mana-value gate).
   - `bounded`: `wider` with steps 1–2, requiring both `p.mv <= card_mv + 1` (one-sided printed ceiling) and `E[mv | 1/1, trial] <= card_mv + 0.75`.
   All variants keep the same set memory, part backoff, and weights of the paired draw. When no candidate satisfies the bound, the generator's paragraph is kept as before.
4. **Two sets of fresh unseen drafts.** Seeds 761–800 and seeds 801–840. No study has used them (earlier studies used up through 760). Set mechanics and body redrawing (`ColorBudget(2024)`) run identically across all five variants.
5. **Measure.**
   - Full census against printed creatures of 2024 to June 2025 on matched slots, with 90% intervals and paired changes against both `paired` and `wider`.
   - Sharing a paragraph within a set, repeated rules text, unread text, set validation, body fallbacks, unsupported set mechanics, starting power plus toughness change, and written-paragraph accounting (`paragraphs`, `rewritten`, `wrote a part`, `nothing kept does it`, `not read back`, `repeated within the set`).
   - Strength measures with paired 90% seed-bootstrap intervals against `wider`:
     - Rewritten listed paragraphs with `min_mv > card_mv + 1` (and also `min_mv > card_mv` and `|mv_diff| > 1`), where `min_mv` uses step 1's composed mana value.
     - Rewritten listed paragraphs whose card has `E[mv | 1/1] - card_mv > 0.75` (and also `> 0.50` and `> 1.00`).
     - All listed-effect creatures (rewritten or kept) with `E[mv | 1/1] - card_mv > 0.75` and `> 1.00`, and with actual redrawn starting body `E[mv | actual] - card_mv > 1.00`.
6. **Decide.** Judge each of `near`, `priced` and `bounded` on each set of drafts. A variant passes only if every criterion below holds on **both** seeds 761–800 and seeds 801–840:
   - Passes the full decision rule of the third test of [listed_effects.md](listed_effects.md) against `paired` (grow itself and grow others closer to print with intervals excluding zero, sharing falls, no other common kind moves away from print by more than 2 creatures per 100 with an interval excluding zero, repeated text does not rise, every set validates, zero unread text).
   - Keeps `wider`'s census: no common kind moves away from print by more than 1.0 creature per 100 relative to `wider` with a paired 90% interval excluding zero, and creatures sharing a paragraph do not rise by more than 1.0 per 100 relative to `wider` with an interval excluding zero.
   - Eliminates high-MV transfers: rewritten paragraphs with `min_mv > card_mv + 1` equal 0 (and fall relative to `wider` with an interval excluding zero).
   - Eliminates model-overpriced rewrites: rewritten paragraphs with `E[mv | 1/1] - card_mv > 0.75` equal 0 (and fall relative to `wider` with an interval excluding zero).
   - Lowers overpriced listed-effect creatures overall: all listed-effect creatures with `E[mv | 1/1] - card_mv > 0.75` fall relative to `wider` with a paired 90% interval excluding zero.
7. **Report the rest whatever the rule says.** Report `E[mv | 1/1] - card_mv > 1.00`, `E[mv | actual] - card_mv > 1.00`, granting a keyword, triggers on entering, abilities for a cost, the kind that moves furthest from `wider`, and read both representative changed cards and the highest-priced remaining cards before reporting.

The printed rates of 2024 to June 2025 are known from earlier studies, so the test is not blind to print. Seeds 761–840 have never been generated.

## Decision

**Yes for `bounded`, and no for `near` and `priced` alone. Requiring both a one-sided printed mana-value ceiling (`p.mv <= card_mv + 1`, with composed triggers carrying `max(clause_mv, min_lead_mv)`) and the fixed `color_power_v2` price ceiling (`E[mv | 1/1] <= card_mv + 0.75`) passes every pre-registered criterion on both sets of 40 fresh unseen drafts (seeds 761–800 and seeds 801–840). It eliminates both tails among rewritten paragraphs—zero of 1,614 rewrites on each set come from a paragraph printed above `card_mv + 1` (down from 48 and 39 in `wider`), and zero exceed `+0.75` expected mana value at a 1/1 body (down from 102 and 81 in `wider`, including 53 and 39 above `+1.00`)—while keeping 94% of `wider`'s rewrites, preserving `wider`'s census within 0.8 creatures per 100 on every common kind, and lowering overpriced listed-effect creatures both at 1/1 and at their actual redrawn starting body. Requiring `|p.mv - mv| <= 1` (`near`) fails on census drift and leaves most model-overpriced rewrites intact. Pricing alone (`priced`) passes census and price checks but still writes 29 and 22 paragraphs printed above `card_mv + 1`. Use `bounded` as the baseline of the next offline studies.**

The two sets of 40 drafts have 3,937 and 3,877 common and uncommon creatures, of which 3,482 and 3,444 fill slots matched to the same 683 printed creatures of 2024 to June 2025. Rates are per 100 rewritten paragraphs (for rewritten tails) or per 100 creatures (for listed-effect totals and census kinds). Intervals are 90% and paired on the same seeds. Two values are seeds 761–800 and seeds 801–840 in that order.

1. **`bounded` passes all eleven criteria on both sets.** Against `paired`, grow itself moves from 15.5 and 15.0 to 11.0 and 10.5 against 9.7 and 9.8 in print (−4.5, −5.1 to −3.9, and −4.5, −5.3 to −3.8), grow others rises from 0.6 and 0.7 to 5.1 and 5.3 against 6.9 and 6.8 (+4.5, +3.9 to +5.1, and +4.5, +3.8 to +5.3), sharing falls from 39.0 and 38.0 to 25.9 and 25.4 (−13.1 and −12.6), repeated rules text falls from 6.51 and 4.99 to 3.23 and 2.70, every set validates, and unread text is zero.
2. **Both rewritten strength tails drop to zero in `bounded`.** Rewritten paragraphs printed above `card_mv + 1` fall from 2.79% (48/1,723) and 2.28% (39/1,708) in `wider` to 0.00% (0/1,614) and 0.00% (0/1,614), changes −2.79 (−3.50 to −2.11) and −2.28 (−2.83 to −1.76). Rewritten paragraphs priced above `+0.75` at 1/1 fall from 5.92% (102/1,723) and 4.74% (81/1,708) to 0.00% (0/1,614) and 0.00% (0/1,614), changes −5.92 (−6.94 to −5.00) and −4.74 (−5.62 to −3.89). Rewritten paragraphs above `+1.00` at 1/1 fall from 3.08% (53) and 2.28% (39) to 0.00% on both sets.
3. **Overpriced listed-effect creatures fall overall, including after body redraws.** Across all 1,807 and 1,770 listed-effect creatures (rewritten or kept in the generator's wording), `E[mv | 1/1] - mv > 0.75` falls from 6.14% (111) and 5.20% (92) in `wider` to 3.82% (69) and 3.62% (64) in `bounded`, changes −2.32 (−2.89 to −1.80) and −1.58 (−2.11 to −1.07). Above `+1.00` at 1/1 falls from 3.32% and 2.54% to 2.16% and 1.86% (−1.16, −1.71 to −0.65, and −0.68, −1.19 to −0.17). At the card's actual starting body redrawn by `ColorBudget(2024)`, `E[mv | actual] - mv > 1.00` falls from 9.08% (164) and 8.31% (147) to 8.41% (152) and 7.57% (134), changes −0.66 (−1.19 to −0.16) and −0.73 (−1.28 to −0.20), both intervals excluding zero. Every remaining listed creature above `+0.75` at 1/1 in `bounded` keeps a generator paragraph that was already overpriced.
4. **`bounded` stays close to `wider`'s census and sharing.** No common kind moves away from print by more than 1.0 relative to `wider`: the furthest move is triggers on entering on seeds 761–800 (−0.78, −1.06 to −0.49; 0.76 further from print) and grow others on seeds 801–840 (−0.52, −0.70 to −0.35; 0.52 further from print). Abilities for a cost move +0.57 (+0.25 to +0.90) and +0.29 (+0.02 to +0.54) from `wider`, ending at 25.7 and 24.6 against 22.0 and 21.8 in print. Granting a keyword moves slightly closer to print than `wider` (−0.09 and −0.06, both intervals excluding zero; +0.03 and +0.12 against `paired`). Creating an artifact token also edges closer to print than `wider` (4.0 → 3.8 against 2.4, and 3.3 → 3.2 against 2.6). Sharing a paragraph relative to `wider` changes by −0.26 (−0.82 to +0.27) and +0.20 (−0.21 to +0.63).
5. **`near` fails three criteria.** Enforcing `|p.mv - mv| <= 1` rejects 234 and 225 rewrites (mostly cheap abilities on 4+ mana creatures) and fails the census drift rule on both sets: triggers on entering move 1.29 and 1.17 further from print than `wider`, grow itself moves 1.01 and 1.07 further, and grow others moves 1.01 and 1.07 further. Meanwhile it still writes 83 (5.57%) and 65 (4.38%) paragraphs priced above `+0.75` at 1/1 (40 and 31 above `+1.00`), fails to lower all-listed `> +0.75` on seeds 801–840 (5.20% → 5.20%, change 0.00), and actually raises `E[mv | actual] - mv > 1.00` on seeds 801–840 from 8.31% to 8.76% (+0.45, +0.06 to +0.86).
6. **`priced` alone fails one criterion on both sets.** Pricing without a printed-MV ceiling passes every census, sharing, and price check, but still writes 29 (1.78%) and 22 (1.35%) paragraphs printed above `card_mv + 1` where neighbor averaging prices rare high-mana abilities low.
7. **Written accounting, bodies and fallbacks.** Of 2,073 and 2,032 listed paragraphs, `wider` rewrites 1,723 and 1,708 (leaving 348 and 322 with nothing kept and 2 not read back); `bounded` rewrites 1,614 and 1,614 (leaving 457 and 416 with nothing kept, 156 and 157 written as a part, and 2 not read back). Rewritten creatures in `bounded` start +0.08 (+0.03 to +0.13) and +0.05 (−0.01 to +0.11) higher in power plus toughness than `paired`, and indistinguishable from `wider` (+0.01, −0.04 to +0.06, and +0.00, −0.06 to +0.06). Body fallbacks are 25 in `paired`, `near`, `priced`, and `bounded` against 26 in `wider` on seeds 761–800 (one `wider` card became unpriceable and fell back to its generator body; `bounded` blocked it), and 24 in all five variants on seeds 801–840. Unsupported set-mechanic slots are 274–277 on seeds 761–800 and 251–256 on seeds 801–840.

![Strength tail rates across all four listed-effect variants on both unseen sets of 40 drafts](distributions/paragraph-strength-bounds.png)

## Strength bounds on both sets of drafts

Rates per 100 rewritten listed paragraphs (first six rows) or per 100 listed-effect creatures (last four rows). Each cell shows `wider → near / priced / bounded`, with `bounded`'s paired 90% change interval against `wider` on the right.

| Measure | 2016–2023 print | Seeds 761–800 (`W → N / P / B`) | `B − W` (761–800) | Seeds 801–840 (`W → N / P / B`) | `B − W` (801–840) |
|---|---:|---:|---:|---:|---:|
| Rewritten printed `> mv + 1` | — | 2.79 → 0.00 / 1.78 / **0.00** | −2.79 (−3.50 to −2.11) | 2.28 → 0.00 / 1.35 / **0.00** | −2.28 (−2.83 to −1.76) |
| Rewritten printed `> mv` | — | 20.43 → 20.48 / 16.81 / **15.37** | −5.06 (−5.83 to −4.26) | 20.73 → 21.24 / 17.67 / **16.48** | −4.25 (−5.11 to −3.45) |
| Rewritten printed `|Δmv| > 1` | — | 13.93 → 0.00 / 13.50 / **12.27** | −1.66 (−2.25 to −1.07) | 13.58 → 0.00 / 13.01 / **12.02** | −1.56 (−2.08 to −1.03) |
| Rewritten `E[1/1] − mv > 0.50` | — | 9.58 → 9.60 / 4.11 / **3.90** | −5.67 (−6.58 to −4.81) | 8.96 → 9.10 / 4.42 / **4.34** | −4.62 (−5.45 to −3.78) |
| Rewritten `E[1/1] − mv > 0.75` | — | 5.92 → 5.57 / 0.00 / **0.00** | −5.92 (−6.94 to −5.00) | 4.74 → 4.38 / 0.00 / **0.00** | −4.74 (−5.62 to −3.89) |
| Rewritten `E[1/1] − mv > 1.00` | — | 3.08 → 2.69 / 0.00 / **0.00** | −3.08 (−3.97 to −2.29) | 2.28 → 2.09 / 0.00 / **0.00** | −2.28 (−3.03 to −1.67) |
| All listed `E[1/1] − mv > 0.50` | 3.48 | 10.18 → 10.13 / 9.02 / **8.91** | −1.27 (−1.73 to −0.87) | 9.83 → 9.94 / 9.21 / **9.32** | −0.51 (−0.83 to −0.20) |
| All listed `E[1/1] − mv > 0.75` | 1.27 | 6.14 → 5.98 / 3.76 / **3.82** | −2.32 (−2.89 to −1.80) | 5.20 → 5.20 / 3.50 / **3.62** | −1.58 (−2.11 to −1.07) |
| All listed `E[1/1] − mv > 1.00` | 0.37 | 3.32 → 3.10 / 2.16 / **2.16** | −1.16 (−1.71 to −0.65) | 2.54 → 2.71 / 1.81 / **1.86** | −0.68 (−1.19 to −0.17) |
| All listed `E[actual] − mv > 1.00` | 1.98 | 9.08 → 9.02 / 8.47 / **8.41** | −0.66 (−1.19 to −0.16) | 8.31 → 8.76 / 7.40 / **7.57** | −0.73 (−1.28 to −0.20) |

## Census on both sets of drafts

Matched common and uncommon creatures per 100 (`Print` is 2024 to June 2025 on matched slots; `Shares a paragraph` is across all common and uncommon creatures with a paragraph). Each variant column shows `paired → wider → near / priced / bounded`.

| Kind | Print | Seeds 761–800 (`Pa → W → N / Pr / B`) | Seeds 801–840 (`Pa → W → N / Pr / B`) |
|---|---:|---:|---:|
| Grow itself (counters) | 9.7, 9.8 | 15.5 → 10.5 → 11.5 / 11.0 / **11.0** | 15.0 → 10.0 → 11.1 / 10.5 / **10.5** |
| Grow others (counters) | 6.9, 6.8 | 0.6 → 5.6 → 4.6 / 5.1 / **5.1** | 0.7 → 5.8 → 4.7 / 5.3 / **5.3** |
| Make creature | 6.9, 6.9 | 12.1 → 8.2 → 8.4 / 8.3 / **8.4** | 11.2 → 7.9 → 8.0 / 8.0 / **8.0** |
| Make artifact | 2.4, 2.6 | 0.0 → 4.0 → 3.7 / 3.9 / **3.8** | 0.0 → 3.3 → 3.2 / 3.3 / **3.2** |
| Shares a paragraph | 7.4 | 39.0 → 26.1 → 27.1 / 25.9 / **25.9** | 38.0 → 25.2 → 25.4 / 25.2 / **25.4** |
| Gain keyword | 10.5, 10.7 | 11.1 → 11.2 → 11.1 / 11.2 / **11.1** | 11.0 → 11.1 → 11.1 / 11.1 / **11.1** |
| Trigger on entering | 31.2, 31.7 | 30.7 → 31.3 → 32.5 / 30.4 / **30.5** | 31.0 → 31.7 → 33.0 / 31.2 / **31.3** |
| Trigger on another event | 20.8, 21.1 | 24.0 → 20.1 → 20.8 / 20.3 / **20.5** | 24.0 → 20.2 → 21.1 / 20.4 / **20.5** |
| Event / grow itself | 3.4, 3.5 | 8.9 → 6.7 → 7.3 / 6.9 / **6.9** | 8.7 → 6.0 → 6.8 / 6.3 / **6.3** |
| Ability for a cost | 22.0, 21.8 | 24.7 → 25.2 → 23.2 / 25.9 / **25.7** | 23.2 → 24.3 → 22.0 / 24.7 / **24.6** |
| Trigger on attacking | 11.5, 11.6 | 6.1 → 7.8 → 7.8 / 7.4 / **7.4** | 7.0 → 8.1 → 8.1 / 8.0 / **8.0** |
| Damage player | 6.7, 6.8 | 4.7 → 5.7 → 5.7 / 5.7 / **5.7** | 4.8 → 6.2 → 6.1 / 6.2 / **6.2** |
| Draw | 10.2, 10.3 | 8.5 → 9.1 → 8.9 / 9.0 / **9.0** | 8.5 → 9.2 → 9.1 / 9.2 / **9.2** |
| Look at cards | 5.2, 5.3 | 0.9 → 0.3 → 0.4 / 0.4 / **0.4** | 1.2 → 0.6 → 0.7 / 0.6 / **0.6** |

![Printed, paired and bounded creatures per 100 on seeds 761 to 800 for the kinds that changed](distributions/paragraph-strength-kinds.png)

## Examples

### Highest-priced `wider` rewrites blocked by `bounded`

The top rewritten creatures in `wider` by `E[mv | 1/1] - mv` on both sets of unseen drafts, alongside what `bounded` produces on the exact same slot (with redrawn starting bodies and `E[1/1] − mv`):

| Seed, cost | `wider` | `bounded` |
|---|---|---|
| 767, `{R}` (C) | Menace, trample. When this creature enters, it deals x damage to target creature an opponent controls, where x is the number of instant and sorcery cards in your graveyard. Cycling `{2}`. **(3/2, +2.62; body fallback)** | Menace, trample. `{1}{R}`, `{T}`: This creature deals 2 damage to target creature an opponent controls. Cycling `{2}`. **(1/1, +1.95; kept generator)** |
| 792, `{G}` (C) | Trample, reach. When this creature enters, create a 2/2 green Wolf creature token. **(1/1, +2.01)** | Trample, reach. When this creature dies, create a 1/1 green Saproling creature token. **(1/1, +1.18; kept generator)** |
| 797, `{G}` (U) | When this creature enters, create two 2/2 green Wolf creature tokens. **(1/2, +1.97)** | Whenever you cast a noncreature spell, create a 1/1 green Saproling creature token. This ability triggers only once each turn. **(1/2, +0.97; kept generator)** |
| 763, `{G}` (C) | Deathtouch. When this creature enters, you may search your library for a basic land card, put it onto the battlefield tapped, then shuffle. **(1/1, +1.22)** | Deathtouch. `{T}`: Add `{G}`. **(1/1, +0.57; kept generator)** |
| 761, `{W}` (U) | When this creature enters, draw a card. **(2/1, +1.05)** | `{1}{W}`, `{T}`: Draw a card. **(2/1, +0.24; kept generator)** |
| 761, `{B}{G}` (U) | `{3}{G}`: Put a +1/+1 counter on target creature. **(2/3, +0.85)** | `{2}{G}`, Exile this card from your graveyard: Put two +1/+1 counters on target creature. Activate only as a sorcery. **(2/3, +0.33; redrawn cheaper)** |
| 804, `{G}` (C) | When this creature enters, create a 2/2 green Wolf creature token. **(2/1, +1.44)** | Whenever you cast a noncreature spell, create a 1/1 green Saproling creature token. This ability triggers only once each turn. **(1/1, +1.00; kept generator)** |
| 808, `{R}` (U) | When this creature enters, it deals 2 damage to any target. **(2/2, +1.24)** | Whenever another creature enters under your control, this creature deals 2 damage to target creature an opponent controls. **(2/2, +0.72; kept generator)** |
| 824, `{R}` (U) | Whenever this creature attacks, put a +1/+1 counter on target creature you control. **(2/3, +1.22)** | Whenever another creature you control dies, put a +1/+1 counter on this creature. This ability triggers only once each turn. **(3/1, +0.62; kept generator)** |
| 834, `{U}` (U) | Whenever this creature attacks, draw a card. **(1/1, +1.18)** | Whenever you cast your second spell each turn, draw a card. This ability triggers only once each turn. **(1/1, +0.97; kept generator)** |

### Highest-priced remaining listed rewrites in `bounded`

After excluding non-listed creatures shifted only by shared set memory, the highest-priced creatures rewritten by `bounded` sit right under the `+0.75` ceiling (`+0.72` to `+0.74` at 1/1):

| Seed, cost | `paired` | `bounded` |
|---|---|---|
| 774, `{B}` (C) | Ward `{1}`. Whenever another creature you control dies, you may pay `{1}`. If you do, put a +1/+1 counter on this creature. This ability triggers only once each turn. **(1/1, +0.64)** | Ward `{1}`. Whenever you sacrifice another permanent, put a +1/+1 counter on this creature. **(1/1, +0.73)** |
| 769, `{W}{U}` (U) | Flying. When this creature enters, exile target tapped creature an opponent controls. Whenever this creature attacks, you may pay `{1}`. If you do, put a +1/+1 counter on this creature. **(2/2, +0.92)** | Flying. Whenever you cast an enchantment spell, this creature deals 1 damage to target creature an opponent controls. Whenever this creature attacks, put a +1/+1 counter on this creature. This ability triggers only once each turn. **(2/2, +0.73)** |
| 770, `{G}` (C) | Trample, reach. `{T}`: Add `{G}`. **(1/1, +0.72)** | Trample, reach. `{T}`, Tap an untapped creature you control: Add one mana of any color. **(1/1, +0.72)** |
| 823, `{2}` (C) | Flying. Whenever this creature attacks, create a 1/1 colorless Thopter artifact creature token with flying. **(1/1, +0.74)** | Flying. Whenever this creature attacks, create a 1/1 colorless Soldier artifact creature token. **(1/1, +0.74)** |
| 803, `{B}` (C) | `{1}{B}`, `{T}`, Pay 1 life: You gain 2 life. Offspring `{1}`. **(1/1, +0.53)** | When this creature enters, you gain 3 life. Offspring `{1}`. **(1/1, +0.74)** |
| 805, `{1}{B}{B}` (U) | `{1}{B}`, `{T}`: Destroy target creature an opponent controls. **(1/1, −0.31)** | When this creature dies, it deals x damage to target creature an opponent controls, where x is the number of instant and sorcery cards in your graveyard. **(1/1, +0.73)** |

Reading all 64 saved examples across both sets surfaced four real observations:

1. **The first `wider` card on seeds 761–800 explains `wider`'s extra body fallback.** Seed 767's `{R}` common had `Menace, trample`, `Cycling {2}`, and `wider`'s entry damage trigger (+2.62 at 1/1); `ColorBudget` could not find a legal body and fell back to the generator's 3/2 (+4.55 actual). `bounded` blocked that rewrite, and `ColorBudget` gave the creature a 1/1.
2. **Keeping the generator's paragraph can occasionally leave an even pricier card.** On seed 762 (`{G}`, Trample) and seed 763 (`{B}`, Flying, menace), `paired` already started at +1.79 and +1.90 at 1/1; `wider` replaced the entry counter trigger with an attack counter trigger (+1.13 and +1.32), which `bounded` rejected because it was still over `+0.75`, falling back to `paired`. Similarly on seed 792 (`{B}`, Flying), `wider`'s attack-token trigger (+1.46) reverted to `paired`'s entry 2/2 Zombie (+1.87).
3. **One remaining wording defect in the bank.** `printed_case` lowercases standalone `X` inside clauses, producing `deals x damage ... where x is` (seed 767 and seed 805). Cost words after commas (`{1}, Sacrifice another creature:`, `{T}, Tap an untapped creature you control:`) are now capitalized cleanly.
4. **Color-pie softness in `Listed`.** On seed 805 (`{1}{B}{B}`), `bounded` wrote a red-style spells-matter damage trigger on a monoblack creature because `Listed` treats matching `p.color` as a preference rather than a hard color-pie restriction when no own-color wording matches the drawn timing and effect.

## Recommendation

1. **Adopt `bounded` as the new baseline for offline paragraph-draw studies.** It passes all pre-registered criteria on both fresh 40-draft sets, eliminates both printed-MV and model-price outliers among rewritten paragraphs, lowers actual-body overshoots after `ColorBudget` redraws, and preserves `wider`'s census and sharing gains.
2. **Next study: bound the generator's own 1-mana listed templates and non-listed `Mix` draws.** Every remaining listed-effect creature above `+0.75` at 1/1 in `bounded` (3.8% and 3.6% against 1.3% in print) comes from a generator paragraph that `bounded` fell back to, and the highest-priced cards overall (`+0.89` to `+1.36`) are now non-listed `Mix` creatures (such as 2-mana anthem/keyword lords).
3. **Fix standalone `X` casing and consider a hard color-pie filter for off-color removal triggers** (like red spells-matter damage on monoblack creatures) in a follow-up bank cleanup.

## Deviations from the plan

- **Implementation bug caught and fixed before reporting.** The first run on seeds 761–840 had a bug in `build_capped` (`scripts/audit_paragraph_strength.py`): it rebuilt the non-listed `Mix` bank without `COLLECTED` and without filtering `train` to `year >= WINDOW`, which shifted non-listed kinds (`timing: activated` +5.2, `effect: tap enemy` +3.8) across all three candidate variants. The bug was caught immediately on inspecting the first output, Run 2 was cancelled, the bugged file was deleted, `build_capped` was fixed with a unit test (`test_build_capped_matches_wider_bank_structure`), and the corrected audit was run twice from scratch on seeds 761–840 (`78e5824`). No pre-registered parameter, threshold, variant, or decision criterion was changed.
- **Exact sparse Stage-2 acceleration.** To keep the 80-seed five-variant audit comfortably inside wall-clock limits without altering a single number, `PriceModel` computes Stage-2 neighbor squared Euclidean distances via sparse matrix multiplication (`DictVectorizer(sparse=True)`) and pre-fitted `PriceModel.probabilities` is used for `ColorBudget` body redrawing instead of refitting `forecast(COLOR_POWER, ...)` once per seed. Unit tests (`test_price_model_matches_exact_color_power_v2` and `test_rebuild_fast_matches_exact_rebuild`) verify exact probability parity (`< 1e-13`) and identical redrawn frames against `audit_set_mechanics.rebuild`.
- **Determinism check.** The corrected unseen audit on seeds 761–840 was run twice independently with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 --workers 4`, and the two JSON outputs were verified byte-for-byte identical via `cmp -s`.

## Limits

- **Generator fallback floor.** When no kept paragraph satisfies the strength bound, `bounded` falls back to the generator's paragraph; all-listed `E[1/1] − mv > 0.75` drops from 6.1% / 5.2% to 3.8% / 3.6%, still above 2016–2023 print's 1.3%, and `E[actual] − mv > 1.00` drops from 9.1% / 8.3% to 8.4% / 7.6% against print's 2.0%.
- **Non-listed creatures are not price-bounded here.** `Mix` paragraphs (e.g., static lord effects) are outside the listed draw and still produce `+0.89` to `+1.36` at 1/1.
- **Model blind spots.** `color_power_v2` prices cards by nearest-neighbor residuals over extracted rule facts, so subtle synergies or color-pie breaks (such as red spells-matter damage on a monoblack creature) are not penalized beyond their extracted facts.
- **Standalone `X` casing.** `printed_case` lowercases standalone `X` in `deals x damage ... where x is`.
- **Not blind to print, and offline only.** The 2024–June 2025 printed rates were known from earlier studies. Production defaults and `color_power_v2` forecasts remain unchanged, the seven reserved expansions (`ECL, TMT, SOS, MSH, HOB, FRA, TRK`) remain closed, and nothing here measures playtesting.

## Reproduction

```
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_paragraph_strength --catalog /path/to/atlas/input/tagged.json --out data/paragraph_strength_v1.json --workers 4
python -m scripts.paragraph_strength_figures
python -m scripts.frozen_prices
python -m pytest -q tests/test_paragraph_strength.py tests/test_paragraph_strength_audit.py tests/test_listed_effects.py tests/test_listed_effects_audit.py tests/test_listed_sound_audit.py tests/test_paragraph_bank.py
```
