# Can the remaining overpriced creature sources be bounded?

## Plan

Follow-up to the [study of paragraph strength](paragraph_strength.md). Its `bounded` draw keeps every rewritten listed-effect paragraph within `p.mv <= card_mv + 1` and `E[mv | 1/1] <= card_mv + 0.75` under the fixed `color_power_v2` model, cutting both rewritten listed tails to zero while keeping the census close to `wider`. Two overpriced creature sources remain untouched:

1. **Non-listed `Mix` draws (`scripts/trigger_mix.py` / `scripts/own_triggers.py`).** `Own.pick` prefers `|p.mv - mv| <= 1` softly but has neither a hard printed mana-value ceiling nor a `color_power_v2` price check, and now writes the highest-priced drawn cards overall (such as a two-mana creature with `"When this creature dies, it deals damage equal to its power to any target."` at `+1.73`, a two-mana `"When this creature enters, return target permanent card from your graveyard to your hand."` at `+1.62`, and repeated two-mana lords at `+0.96` to `+1.39`).
2. **Listed-effect generator fallbacks (`BoundedListed`).** When `BoundedListed` draws an effect `found` whose kept paragraphs (and parts) all exceed `p.mv <= card_mv + 1` or `E[mv | 1/1] <= card_mv + 0.75`, it falls back to the generator's existing paragraph even when that generator paragraph is itself already overpriced (`> +0.75` at 1/1, such as a one-mana `"When this creature enters, destroy target artifact or enchantment."` at `+1.59` or a one-mana `"When this creature enters, this creature deals 2 damage to target creature an opponent controls."` at `+1.24`). That fallback accounts for 100% of remaining listed-effect creatures above `+0.75` at 1/1 (`3.82%` and `3.62%` on seeds 761–840 against `1.27%` in 2016–2023 print).

This study tests bounding non-listed `Mix` draws, conditionally rescuing overpriced listed-effect fallbacks within the creature's own color(s), and combining both. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed, and leave the seven reserved expansions closed.

What was seen before this plan, on 2016–2023 print and the fit drafts of seeds 481–520 only (nothing was run on seeds 841–920):

- Under PR #63's `bounded` baseline on seeds 481–520 (3,939 creatures: 2,159 non-listed, 1,780 listed):
  - Across all 3,939 creatures, `E[mv | 1/1] - mv > 0.75` occurs on `2.34%` (92 cards; vs `1.27%` in 2016–2023 print), `> +1.00` on `0.96%` (38; vs `0.37%` in print), and `E[mv | actual] - mv > 1.00` on `6.02%` (237; vs `1.98%` in print).
  - Among the 2,159 non-listed creatures, `0` of 2,219 `Mix`-rewritten paragraphs are printed above `card_mv + 1`, but `31` (`1.40%`) land on cards priced above `+0.75` at 1/1 (`28` non-listed creatures, `1.30%`, plus `104` or `4.82%` above `+1.00` at actual body).
  - Among the 1,780 listed-effect creatures, `0` of 1,573 rewritten paragraphs exceed `+0.75`, while `64` (`3.60%`) kept generator fallbacks exceed `+0.75` at 1/1 (`31` or `1.74%` exceed `+1.00`; `133` or `7.47%` exceed `+1.00` at actual body).
  - Of those 64 overpriced listed-effect fallbacks, 56 have at least one affordable bank paragraph (`p.mv <= card_mv + 1` and `E[mv | 1/1] <= card_mv + 0.75`) in the same listed family; restricting the rescue pool to paragraphs printed in the creature's own color(s) (`p.color == group or p.color in card["colors"]`) avoids cross-color pie leaks (such as blue `-2/-0` or black `-2/-2` landing on a mono-red creature, or black life-drain landing on a mono-green creature) while still rescuing 45 paragraphs.
- Checking the variants on seeds 481–520 against `bounded` and 2016–2023 print:
  - Bounding `Mix` alone (`mix_bounded`, applying `p.mv <= card_mv + 1` and `E[mv | 1/1] <= card_mv + 0.75` sequentially across paragraphs in `Own`/`Mix` and `spare.redraw`) cuts `Mix`-rewritten paragraphs above `+0.75` from `31` (`1.40%`) to `0` (`0.00%`), lowers non-listed creatures above `+0.75` at 1/1 from `1.30%` (28) to `0.09%` (2, both vanilla creatures with set mechanics appended later), lowers non-listed `E[actual] - mv > 1.00` from `4.82%` to `4.40%`, and shifts no common kind away from print by more than `0.15` relative to `bounded`.
  - Conditional own-color listed rescue alone (`listed_rescued`, rescuing only when `BoundedListed.pick_for_row` fails AND the card's current rules text already exceeds `card_mv + 0.75` at 1/1) rescues 45 paragraphs, cuts listed creatures above `+0.75` at 1/1 from `3.60%` (64) to `1.18%` (21, near 2016–2023 print's `1.27%`), cuts listed `E[actual] - mv > 1.00` from `7.47%` to `5.96%`, and moves the furthest common kind (`timing: dies`) by `+0.41` relative to `bounded` (`timing: activated` `+0.13`). Reading the rescued cards showed natural on-color replacements (such as red ETB 2 damage → `{T}, Sacrifice: 1 damage`, black ETB destroy → dies `-1/-1`, white ETB Disenchant → `{1}, Sacrifice: Disenchant`).
  - Combining both (`creature_bounded`) cuts all creatures above `+0.75` at 1/1 from `2.34%` (92) to `0.58%` (23), `> +1.00` at 1/1 from `0.96%` (38) to `0.25%` (10), and `E[actual] - mv > 1.00` from `6.02%` (237) to `5.10%` (201, `−0.91`, `−1.13` to `−0.71`), with zero rewritten strength violations, flat body fallbacks (25), and max census shift `0.41` against `bounded`.

1. **Strength-bounded `Mix` (`BoundedOwn` / `BoundedMix`).** Enforce `p.mv <= card_mv + 1` and `E[mv | 1/1, trial] <= card_mv + 0.75` sequentially as each paragraph is chosen in `Mix.rewrite` (and in `spare.redraw` if `Mix` falls back), preserving `Own`'s exact preference hierarchy (`|p.mv - mv| <= 1` then own color) over affordable candidates. Opt-in via `scripts/creature_strength.py` so earlier audits stay identical.
2. **Conditional own-color listed-fallback rescue (`BoundedListed(..., rescue_over=0.75)`).** When `BoundedListed.pick_for_row` finds no affordable paragraph matching `found` or a part of `found`, check the card's current rules text under `PriceModel` at 1/1. Only if `E[mv | 1/1, current] > card_mv + 0.75`, redraw `does` from bank paragraphs in the same listed family `at` that satisfy `p.mv <= card_mv + 1`, `E[mv | 1/1, trial] <= card_mv + 0.75`, and `p.color == group or p.color in card["colors"]`, weighted by the same color-backed-off printed distribution. Already-affordable cards (`<= card_mv + 0.75`) are never altered, and off-color paragraphs are never borrowed. Opt-in via `rescue_over=None` default on `BoundedListed`.
3. **Five variants on identical drafts, no new weights.**
   - `paired`: the confirmed paired draw (reference for the listed-effects census rule).
   - `bounded`: PR #63's winning baseline (`BoundedListed` with `mv_mode="ceil1"` and `price_tol=0.75`; unbounded `Mix`; no fallback rescue).
   - `mix_bounded`: `bounded` + step 1 (bounded `Mix`, no listed fallback rescue).
   - `listed_rescued`: `bounded` + step 2 (unbounded `Mix`, conditional own-color listed fallback rescue).
   - `creature_bounded`: `bounded` + steps 1 and 2 combined.
   All variants share the same capped bank (`build_capped`), set memory, part backoff, and weights of the paired draw.
4. **Two sets of fresh unseen drafts.** Seeds 841–880 and seeds 881–920. No study has used them (earlier studies used up through 840). Set mechanics and body redrawing (`ColorBudget(2024)`) run identically across all five variants.
5. **Measure.**
   - Full census against printed creatures of 2024 to June 2025 on matched slots, with 90% intervals and paired changes against both `paired` and `bounded`.
   - Sharing a paragraph within a set, repeated rules text, unread text, set validation, body fallbacks, unsupported set mechanics, starting power plus toughness change, and written-paragraph accounting (including rescued listed count).
   - Strength measures with paired 90% seed-bootstrap intervals against `bounded`:
     - Rewrite-time checks: `Mix`-rewritten paragraphs with `min_mv > card_mv + 1` or `E[mv | 1/1] - card_mv > 0.75` (and `> 0.50`, `> 1.00`), and listed-rewritten paragraphs with `min_mv > card_mv + 1` or `E[mv | 1/1] - card_mv > 0.75` (and `> 0.50`, `> 1.00`).
     - Post-set-mechanic and post-body-redraw creature totals across all creatures, non-listed creatures, and listed-effect creatures: `E[mv | 1/1] - card_mv > 0.50`, `> 0.75`, `> 1.00`, and `E[mv | actual] - card_mv > 1.00`.
6. **Decide.** Judge each of `mix_bounded`, `listed_rescued`, and `creature_bounded` on each set of drafts. A variant passes only if every criterion below holds on **both** seeds 841–880 and seeds 881–920:
   - Passes the full listed-effects decision rule against `paired` (grow itself and grow others closer to print with intervals excluding zero, sharing falls, no other common kind moves away from print by more than 2 creatures per 100 with an interval excluding zero, repeated text does not rise, every set validates, zero unread text).
   - Keeps `bounded`'s census: no common kind moves away from print by more than 1.0 creature per 100 relative to `bounded` with a paired 90% interval excluding zero.
   - Keeps `bounded`'s sharing: creatures sharing a paragraph do not rise by more than 1.0 per 100 relative to `bounded` with an interval excluding zero.
   - Zero rewritten listed paragraphs printed above `card_mv + 1` or priced above `+0.75` at 1/1.
   - Zero `Mix`-rewritten paragraphs printed above `card_mv + 1` or priced above `+0.75` at 1/1 (and `Mix`-rewritten `> +0.75` falls relative to `bounded` with an interval excluding zero).
   - Listed-effect creatures priced above `+0.75` at 1/1 fall relative to `bounded` with a paired 90% interval excluding zero.
   - All creatures priced above `+0.75` at 1/1 fall relative to `bounded` with a paired 90% interval excluding zero.
   - All creatures priced above `+1.00` at their actual redrawn starting body fall relative to `bounded` with a paired 90% interval excluding zero.
7. **Report the rest whatever the rule says.** Report `E[mv | 1/1] - card_mv > 1.00`, non-listed and listed splits separately at 1/1 and actual body, triggers on entering, triggers on dying, abilities for a cost, creating an artifact token, the kind that moves furthest from `bounded`, and read changed `Mix` cards, rescued listed cards, and the highest-priced remaining cards before reporting.

The printed rates of 2024 to June 2025 are known from earlier studies, so the test is not blind to print. Seeds 841–920 have never been generated.

## Decision

**Yes for `creature_bounded`, and no for `mix_bounded` or `listed_rescued` alone. Combining strength-bounded `Mix` draws (`BoundedOwn` / `BoundedMix`, enforcing `p.mv <= card_mv + 1` and `E[mv | 1/1] <= card_mv + 0.75` sequentially) with conditional own-color listed-fallback rescue (`BoundedListed(..., rescue_over=0.75)`) passes all thirteen pre-registered criteria on both sets of 40 fresh unseen drafts (seeds 841–880 and seeds 881–920). It eliminates every remaining rewritten strength tail—zero of 2,251 and 2,249 `Mix`-rewritten paragraphs exceed `+0.75` at 1/1 (down from 41 and 36 in `bounded`), and zero of 1,648 and 1,619 listed-rewritten paragraphs exceed `card_mv + 1` or `+0.75`—cuts all creatures priced above `+0.75` at 1/1 by 87% and 78% (`2.30% → 0.30%` and `2.56% → 0.55%`, well below 2016–2023 print's `1.27%`), lowers actual-body overshoots above `+1.00` by almost a full creature per 100 (`6.04% → 5.07%` and `6.10% → 5.12%`), and preserves `bounded`'s census within `0.51` creatures per 100 on every common kind with no increase in paragraph sharing. Running either change alone leaves the other source untouched and fails only that source's criterion. Use `creature_bounded` as the baseline of the next offline studies.**

The two sets of 40 drafts have 4,004 and 3,986 common and uncommon creatures (2,237 and 2,201 non-listed; 1,767 and 1,785 with a listed effect), of which 3,559 and 3,541 fill slots matched to the same 683 printed creatures of 2024 to June 2025. Rates are per 100 rewritten paragraphs (for rewritten tails) or per 100 creatures (for creature totals and census kinds). Intervals are 90% and paired on the same seeds. Two values are seeds 841–880 and seeds 881–920 in that order.

1. **`creature_bounded` passes all thirteen criteria on both sets.** Against `paired`, grow itself moves from 14.9 and 14.0 to 10.8 and 10.2 against 9.7 and 9.8 in print (−4.2, −4.6 to −3.6, and −3.9, −4.4 to −3.3), grow others rises from 0.5 and 0.6 to 4.7 and 4.6 against 6.7 and 6.7 (+4.2, +3.6 to +4.7, and +4.0, +3.5 to +4.5), sharing falls from 36.0 and 37.3 to 23.3 and 24.8 (−12.7 and −12.6), repeated rules text falls from 5.46 and 5.59 to 2.93 and 2.75, every set validates, and unread text is zero.
2. **Every rewritten strength tail is zero in `creature_bounded`.** `Mix`-rewritten paragraphs printed above `card_mv + 1` stay at `0.00%` (0/2,251 and 0/2,249), while `Mix`-rewritten paragraphs priced above `+0.75` at 1/1 drop from `1.82%` (41/2,251) and `1.60%` (36/2,249) in `bounded` to **`0.00%`** on both sets (−1.82, −2.40 to −1.30, and −1.60, −2.03 to −1.17), including all 11 and 17 above `+1.00`. Listed-rewritten paragraphs stay at `0.00%` above `card_mv + 1`, `0.00%` above `+0.75`, and `0.00%` above `+1.00` across all 1,648 and 1,619 rewrites.
3. **Both creature subgroups drop sharply at 1/1 and at actual redrawn bodies, and the two fixes add cleanly.**
   - **Non-listed creatures (2,237 and 2,201):** `E[mv | 1/1] − mv > 0.75` falls from `1.74%` (39) and `1.41%` (31) in `bounded` to **`0.04%` (1)** and **`0.00%` (0)** (−1.70, −2.23 to −1.21, and −1.41, −1.79 to −1.02); `> +1.00` at 1/1 drops from `0.49%` (11) and `0.64%` (14) to **`0.00%` (0)** on both sets; `E[mv | actual] − mv > 1.00` falls from `4.87%` (109) and `5.13%` (113) to **`4.20%` (94)** and **`4.41%` (97)** (−0.67, −0.96 to −0.40, and −0.73, −1.01 to −0.47).
   - **Listed-effect creatures (1,767 and 1,785):** `E[mv | 1/1] − mv > 0.75` falls from `3.00%` (53) and `3.98%` (71) in `bounded` to **`0.62%` (11)** and **`1.23%` (22)** (−2.38, −2.99 to −1.82, and −2.75, −3.29 to −2.20), matching or beating 2016–2023 print's `1.27%`; `> +1.00` at 1/1 falls from `1.42%` (25) and `2.19%` (39) to **`0.34%` (6)** and **`1.12%` (20)** (−1.07 and −1.06); `E[mv | actual] − mv > 1.00` falls from `7.53%` (133) and `7.28%` (130) to **`6.17%` (109)** and **`5.99%` (107)** (−1.36, −1.84 to −0.96, and −1.29, −1.73 to −0.91).
   - **All creatures (4,004 and 3,986):** `E[mv | 1/1] − mv > 0.75` falls from `2.30%` (92) and `2.56%` (102) to **`0.30%` (12)** and **`0.55%` (22)** (−2.00, −2.31 to −1.69, and −2.01, −2.33 to −1.67); `> +1.00` at 1/1 falls from `0.90%` (36) and `1.33%` (53) to **`0.15%` (6)** and **`0.50%` (20)** (−0.75 and −0.83); `E[mv | actual] − mv > 1.00` falls from `6.04%` (242) and `6.10%` (243) to **`5.07%` (203)** and **`5.12%` (204)** (−0.97, −1.22 to −0.74, and −0.98, −1.24 to −0.73). The two interventions are essentially additive: `mix_bounded` alone contributes −0.95 / −0.78 on `all > +0.75` (−0.38 / −0.40 actual) and `listed_rescued` alone contributes −1.05 / −1.23 (−0.60 / −0.58 actual).
4. **`creature_bounded` keeps `bounded`'s census and sharing tightly intact.** Zero common kinds exceed the `1.0` drift ceiling on either set. The furthest common kind moving away from print relative to `bounded` is **triggers on dying** (`timing: dies`) at `+0.28` (+0.14 to +0.44; `5.4 → 5.7` against `4.4` in print) on seeds 841–880 and `+0.51` (+0.28 to +0.76; `5.5 → 6.0` against `4.3` in print) on seeds 881–920. **Triggers on entering** change by `0.00` (−0.20 to +0.17) and `−0.25` (−0.49 to −0.04; `29.7 → 29.4` vs `31.2`). **Abilities for a cost** actually edge closer to print (`−0.20`, −0.40 to +0.02, and `−0.11`, −0.34 to +0.11; ending at `23.9` and `24.2` vs `22.3` and `22.1`). Because more than half of listed rescues are in the `tokens` family (24 of 42 and 29 of 49, swapping overpriced 1-mana ETB creature-token fallbacks for cheaper dies or Treasure/Food triggers), **creating a creature token** moves closer to print (`8.5 → 8.1` vs `7.1`, and `8.4 → 7.9` vs `7.0`; `−0.39` and `−0.48`), while **creating an artifact token** (below the 5% common-kind cutoff) rises by `+0.39` (+0.24 to +0.57; `3.5 → 3.9` vs `2.5`) and `+0.48` (+0.32 to +0.65; `3.7 → 4.2` vs `2.6`). Paragraph sharing is flat against `bounded`: `+0.03` (−0.35 to +0.43) and `+0.11` (−0.29 to +0.52).
5. **Each half fails only the other half's criterion.** `mix_bounded` passes twelve of thirteen criteria on both sets, failing only `listed creatures priced above +0.75 at 1/1 fell against bounded` (3.00% → 3.00% and 3.98% → 3.98%). `listed_rescued` passes twelve of thirteen criteria on both sets, failing only `zero Mix-rewritten paragraphs printed above mv + 1 or priced above +0.75 at 1/1` (still writing 41 and 36 overpriced `Mix` paragraphs).
6. **Written accounting, bodies, and fallbacks.** Of 2,038 and 2,034 listed paragraphs, `bounded` rewrites 1,604 and 1,568 (leaving 433 and 464 with nothing kept and 1 and 2 not read back). `creature_bounded` rescues **42** and **49** overpriced listed fallbacks (24 and 29 tokens, 6 and 10 draw, 5 and 6 creature removal, 4 and 1 counters, 2 and 3 artifact/enchantment removal, 1 and 0 loot/rummage), lifting total rewritten listed paragraphs to 1,648 (+44) and 1,619 (+51)—two extra non-rescue rewrites per set occur when rescuing paragraph 1 on a two-paragraph creature frees budget room for paragraph 2 to redraw normally under `+0.75`. Across the 111 and 112 creatures whose text differs between `bounded` and `creature_bounded`, starting power plus toughness is unchanged (`−0.03`, −0.13 to +0.06, and `0.00`, −0.09 to +0.10; `+0.10` and `+0.07` vs `paired`). Body fallbacks stay identical across all five variants (`24` on every variant on both sets), and unsupported set-mechanic slots stay flat (`247–248` and `266–273`).

![Strength tail rates across all four variants on both unseen sets of 40 drafts](distributions/creature-strength-bounds.png)

## Strength bounds on both sets of drafts

Rates per 100 rewritten paragraphs (first six rows) or per 100 creatures (remaining rows). Each cell shows `bounded → mix_bounded / listed_rescued / creature_bounded`, with `creature_bounded`'s paired 90% change interval against `bounded` on the right.

| Measure | 2016–2023 print | Seeds 841–880 (`B → M / L / CB`) | `CB − B` (841–880) | Seeds 881–920 (`B → M / L / CB`) | `CB − B` (881–920) |
|---|---:|---:|---:|---:|---:|
| `Mix` rewritten printed `> mv + 1` | — | 0.00 → 0.00 / 0.00 / **0.00** | +0.00 (+0.00 to +0.00) | 0.00 → 0.00 / 0.00 / **0.00** | +0.00 (+0.00 to +0.00) |
| `Mix` rewritten `E[1/1] − mv > 0.75` | — | 1.82 → 0.00 / 1.82 / **0.00** | −1.82 (−2.40 to −1.30) | 1.60 → 0.00 / 1.60 / **0.00** | −1.60 (−2.03 to −1.17) |
| `Mix` rewritten `E[1/1] − mv > 1.00` | — | 0.49 → 0.00 / 0.49 / **0.00** | −0.49 (−0.75 to −0.27) | 0.76 → 0.00 / 0.76 / **0.00** | −0.76 (−1.09 to −0.47) |
| Listed rewritten printed `> mv + 1` | — | 0.00 → 0.00 / 0.00 / **0.00** | +0.00 (+0.00 to +0.00) | 0.00 → 0.00 / 0.00 / **0.00** | +0.00 (+0.00 to +0.00) |
| Listed rewritten `E[1/1] − mv > 0.75` | — | 0.00 → 0.00 / 0.00 / **0.00** | +0.00 (+0.00 to +0.00) | 0.00 → 0.00 / 0.00 / **0.00** | +0.00 (+0.00 to +0.00) |
| Listed rewritten `E[1/1] − mv > 0.50` | — | 5.17 → 5.17 / 6.98 / **6.98** | +1.80 (+1.29 to +2.34) | 3.76 → 3.76 / 5.93 / **5.93** | +2.17 (+1.65 to +2.69) |
| Non-listed `E[1/1] − mv > 0.75` | 1.27 | 1.74 → 0.04 / 1.74 / **0.04** | −1.70 (−2.23 to −1.21) | 1.41 → 0.00 / 1.41 / **0.00** | −1.41 (−1.79 to −1.02) |
| Non-listed `E[1/1] − mv > 1.00` | 0.37 | 0.49 → 0.00 / 0.49 / **0.00** | −0.49 (−0.76 to −0.27) | 0.64 → 0.00 / 0.64 / **0.00** | −0.64 (−0.89 to −0.40) |
| Non-listed `E[actual] − mv > 1.00` | 1.98 | 4.87 → 4.20 / 4.87 / **4.20** | −0.67 (−0.96 to −0.40) | 5.13 → 4.41 / 5.13 / **4.41** | −0.73 (−1.01 to −0.47) |
| Listed `E[1/1] − mv > 0.75` | 1.27 | 3.00 → 3.00 / 0.62 / **0.62** | −2.38 (−2.99 to −1.82) | 3.98 → 3.98 / 1.23 / **1.23** | −2.75 (−3.29 to −2.20) |
| Listed `E[1/1] − mv > 1.00` | 0.37 | 1.42 → 1.42 / 0.34 / **0.34** | −1.07 (−1.51 to −0.70) | 2.19 → 2.19 / 1.12 / **1.12** | −1.06 (−1.42 to −0.74) |
| Listed `E[actual] − mv > 1.00` | 1.98 | 7.53 → 7.53 / 6.17 / **6.17** | −1.36 (−1.84 to −0.96) | 7.28 → 7.28 / 5.99 / **5.99** | −1.29 (−1.73 to −0.91) |
| All creatures `E[1/1] − mv > 0.50` | 3.48 | 6.14 → 5.29 / 5.87 / **5.02** | −1.12 (−1.47 to −0.81) | 5.95 → 5.22 / 5.59 / **4.87** | −1.08 (−1.36 to −0.80) |
| All creatures `E[1/1] − mv > 0.75` | 1.27 | 2.30 → 1.35 / 1.25 / **0.30** | −2.00 (−2.31 to −1.69) | 2.56 → 1.78 / 1.33 / **0.55** | −2.01 (−2.33 to −1.67) |
| All creatures `E[1/1] − mv > 1.00` | 0.37 | 0.90 → 0.62 / 0.42 / **0.15** | −0.75 (−0.98 to −0.55) | 1.33 → 0.98 / 0.85 / **0.50** | −0.83 (−1.06 to −0.62) |
| All creatures `E[actual] − mv > 1.00` | 1.98 | 6.04 → 5.67 / 5.45 / **5.07** | −0.97 (−1.22 to −0.74) | 6.10 → 5.70 / 5.52 / **5.12** | −0.98 (−1.24 to −0.73) |

*(Note: `Listed rewritten E[1/1] − mv > 0.50` rises by `+1.80` and `+2.17` mechanically because the 42 and 49 newly rescued 1-mana and 2-mana cards move from `> +0.75` unrewritten fallbacks into the `(+0.50, +0.75]` rewritten band, while `Listed E[1/1] − mv > 0.50` overall falls by `−0.62` and `−0.78`.)*

## Census on both sets of drafts

Matched common and uncommon creatures per 100 (`Print` is 2024 to June 2025 on matched slots; `Shares a paragraph` is across all common and uncommon creatures with a paragraph). Each variant column shows `paired → bounded → mix_bounded / listed_rescued / creature_bounded`.

| Kind | Print | Seeds 841–880 (`Pa → B → M / L / CB`) | Seeds 881–920 (`Pa → B → M / L / CB`) |
|---|---:|---:|---:|
| Grow itself (counters) | 9.7, 9.8 | 14.9 → 10.8 → 10.8 / 10.8 / **10.8** | 14.0 → 10.2 → 10.2 / 10.2 / **10.2** |
| Grow others (counters) | 6.7, 6.7 | 0.5 → 4.7 → 4.7 / 4.7 / **4.7** | 0.6 → 4.6 → 4.6 / 4.6 / **4.6** |
| Make creature | 7.1, 7.0 | 12.0 → 8.5 → 8.5 / 8.1 / **8.1** | 12.0 → 8.4 → 8.4 / 7.9 / **7.9** |
| Make artifact | 2.5, 2.6 | 0.0 → 3.5 → 3.5 / 3.9 / **3.9** | 0.0 → 3.7 → 3.7 / 4.2 / **4.2** |
| Shares a paragraph | 7.4 | 36.0 → 23.3 → 23.3 / 23.3 / **23.3** | 37.3 → 24.7 → 24.7 / 24.7 / **24.8** |
| Gain keyword | 10.6, 10.7 | 9.8 → 10.0 → 9.9 / 10.0 / **9.9** | 11.3 → 11.5 → 11.5 / 11.5 / **11.5** |
| Pump itself | 8.8, 8.7 | 10.4 → 10.4 → 10.5 / 10.4 / **10.5** | 11.5 → 11.5 → 11.8 / 11.5 / **11.8** |
| Trigger on entering | 31.0, 31.2 | 30.5 → 30.0 → 30.0 / 30.0 / **30.0** | 29.9 → 29.7 → 29.7 / 29.4 / **29.4** |
| Trigger on dying | 4.4, 4.3 | 5.4 → 5.4 → 5.4 / 5.7 / **5.7** | 6.0 → 5.5 → 5.5 / 6.0 / **6.0** |
| Trigger on another event | 20.6, 20.8 | 24.5 → 20.4 → 20.4 / 20.3 / **20.3** | 24.2 → 21.1 → 21.1 / 20.8 / **20.8** |
| Event / grow itself | 3.3, 3.5 | 9.1 → 7.0 → 7.0 / 7.1 / **7.1** | 8.5 → 6.6 → 6.6 / 6.6 / **6.6** |
| Ability for a cost | 22.3, 22.1 | 22.8 → 24.1 → 24.1 / 23.9 / **23.9** | 23.0 → 24.3 → 24.3 / 24.2 / **24.2** |
| Trigger on attacking | 11.6, 11.6 | 6.2 → 7.8 → 7.8 / 7.8 / **7.8** | 6.4 → 7.7 → 7.7 / 7.7 / **7.7** |
| Damage player | 6.7, 6.8 | 4.7 → 6.0 → 6.0 / 6.0 / **6.0** | 4.4 → 5.6 → 5.6 / 5.6 / **5.6** |
| Draw | 10.1, 10.2 | 8.4 → 8.8 → 8.8 / 8.8 / **8.8** | 8.8 → 9.1 → 9.1 / 9.1 / **9.1** |
| Look at cards | 5.3, 5.5 | 0.7 → 0.3 → 0.3 / 0.3 / **0.3** | 0.6 → 0.2 → 0.2 / 0.2 / **0.2** |

![Printed, paired and creature-bounded creatures per 100 on seeds 841 to 880 for the kinds that changed](distributions/creature-strength-kinds.png)

## Examples

### Highest-priced non-listed `Mix` cards replaced by `creature_bounded`

Representative top changed non-listed cards across both unseen sets (redrawn starting body and `E[1/1] − mv` in parentheses):

| Seed, cost | `bounded` | `creature_bounded` |
|---|---|---|
| 916, `{R}` (C) | Trample. When this creature dies, it deals damage equal to its power to any target. **(1/1, +2.06)** | Trample. When this creature dies, exile target card from an opponent's graveyard. **(1/1, +0.69)** |
| 864, `{U}{R}` (U) | Haste. When this creature dies, it deals damage equal to its power to any target. **(2/2, +1.73)** | Haste. When this creature dies, mill four cards. **(2/2, +0.33)** |
| 907, `{G}{U}` (U) | When this creature enters, return target permanent card from your graveyard to your hand. **(2/4, +1.62)** | When this creature enters, you may mill four cards. **(2/4, +0.41)** |
| 901, `{G}{W}` (U) | Trample. When this creature enters, return target permanent card from your graveyard to your hand. **(2/2, +1.61)** | Trample. When this creature enters, target creature gets +2/+0 until end of turn. **(2/2, +0.48)** |
| 852, `{G}{W}` (U) | Reach, flash. Other creatures you control with flying get +1/+1. **(2/2, +1.39)** | Reach, flash. This creature must be blocked if able. **(2/2, +0.42)** |
| 860, `{U}{U}` (U) | Ward `{1}`, flying. When this creature enters, return target creature an opponent controls to its owner's hand. **(0/4, +1.29)** | Ward `{1}`, flying. When this creature enters, tap target creature an opponent controls. **(3/2, +0.61)** |
| 886, `{G}{W}` (U) | Other creatures you control have trample. Whenever you cast a noncreature spell, this creature gains indestructible until end of turn. **(2/2, +1.17)** | During your turn, this creature has first strike. Whenever you cast a noncreature spell, this creature gains indestructible until end of turn. **(2/2, +0.48)** |
| 853, `{R}` (C) | Menace, trample. Whenever you cast an instant or sorcery spell, this creature deals 1 damage to each opponent. **(1/1, +1.15)** | Menace, trample. Whenever an enchantment you control enters, this creature can attack this turn as though it didn't have defender. **(1/1, +0.36; non-defender flaw)** |

### Highest-priced listed-effect generator fallbacks rescued by `creature_bounded`

Representative top rescued listed-effect cards across both unseen sets (all strictly on-color):

| Seed, cost | `bounded` (generator fallback) | `creature_bounded` (on-color rescue) |
|---|---|---|
| 857, `{R}` (C) | When this creature enters, destroy target artifact. **(2/1, +1.61)** | `{1}`, Sacrifice this creature: Destroy target artifact. **(2/1, +0.16)** |
| 918, `{G}{U}` (U) | When this creature enters, destroy target artifact or enchantment. **(2/2, +1.58)** | `{1}`, Sacrifice this creature: Destroy target artifact or enchantment. **(2/2, +0.15)** |
| 901, `{G}` (C) | Vigilance. When this creature enters, if you control another creature, put a +1/+1 counter on this creature. **(0/1, +1.53)** | Vigilance. `{3}{G}`: Put a +1/+1 counter on this creature. **(1/2, +0.31)** |
| 917, `{B}` (C) | Deathtouch, flying. When this creature dies, create a 2/2 black Zombie creature token. **(1/1, +1.50)** | Deathtouch, flying. Whenever this creature deals damage to an opponent, create a Treasure token. **(1/1, +0.63)** |
| 874, `{W}` (C) | When this creature enters, put a +1/+1 counter on this creature. **(1/1, +1.29)** | Whenever this creature becomes tapped, put a +1/+1 counter on this creature. This ability triggers only once each turn. **(2/2, +0.63)** |
| 875, `{1}{B}` (C) | Flying, deathtouch. `{1}{B}`, `{T}`: Target creature an opponent controls gets −2/−2 until end of turn. **(1/1, +1.26)** | Flying, deathtouch. Whenever you draw your second card each turn, target creature an opponent controls gets −2/−2 until end of turn. **(1/1, +0.33)** |
| 899, `{R}{G}` (C) | When this creature enters, create a 1/1 red Goblin creature token. Whenever another creature you control dies, put a +1/+1 counter on this creature. This ability triggers only once each turn. **(3/1, +1.25)** | When this creature enters or dies, create a Treasure token. Whenever you gain life, put a +1/+1 counter on this creature. **(3/1, +0.65; rescue unlocked paragraph 2)** |
| 878, `{R}{G}` (C) | When this creature enters, this creature deals 2 damage to target creature an opponent controls. **(1/3, +1.23)** | `{T}`, Sacrifice this creature: It deals 1 damage to any target. **(1/3, +0.57)** |
| 867, `{W}{B}{G}` (U) | `{1}{W}`, `{T}`: This creature fights up to one target creature you don't control. **(3/2, +1.19)** | When this creature dies, target creature an opponent controls gets −1/−1 until end of turn. **(3/2, +0.30)** |
| 888, `{G}` (C) | When this creature enters, draw a card. **(2/1, +1.09)** | When this creature dies, draw a card. **(2/1, +0.63)** |

### Highest-priced remaining creatures in `creature_bounded`

After bounding `Mix` and rescuing fallbacks, only 12 of 4,004 (seeds 841–880) and 22 of 3,986 (seeds 881–920) creatures remain above `+0.75` at 1/1:

| Seed, cost | `creature_bounded` | Why it remained above `+0.75` |
|---|---|---|
| 910, `{R}` (C) | Trample, menace. When this creature enters, exile the top card of your library. Until the end of your next turn, you may play that card. **(1/1, +1.79)** | Two keywords + listed `draw` on a 1-drop; no own-color `draw` bank entry fits under `+0.75` with `Trample, menace`. |
| 875, `{W}` (C) | Vigilance, flying. Whenever you cast a noncreature spell, you may pay `{1}`. If you do, create a 1/1 white Soldier creature token. This ability triggers only once each turn. **(1/1, +1.69)** | Two keywords (`Vigilance, flying`) + listed `tokens` on a 1-drop; no own-color token entry fits under `+0.75`. |
| 893, `{W}` (U) | Double strike, flying. Disguise `{1}{W}`. When this creature is turned face up, draw a card. Whenever another creature you control dies, put a +1/+1 counter on this creature. This ability triggers only once each turn. **(1/1, +1.65)** | `Double strike, flying` on a 1-drop plus a set mechanic (`Disguise`) appended after paragraph drawing. |
| 902, `{G}` (C) | When this creature enters, destroy target artifact or enchantment. **(0/3, +1.62)** | `artifact_enchantment_removal` has only 2 distinct kept entries in the bank; none meets both `p.mv <= 2` and own-color `G` for a 1-drop (it rescues `{G}{U}` at `mv = 2`, seed 918, where `p.mv = 3 <= mv + 1`). |
| 879, `{G}{W}` (U) | Whenever you gain life, untap this creature. Cycling `{2}`. **(3/2, +0.90)** | The **only** remaining non-listed creature above `+0.75` across all 4,438 non-listed creatures in both sets: `Mix` chose an affordable trigger (`<= +0.75`), and set mechanics later appended `Cycling {2}`. |

Reading all 68 changed `Mix`, rescued listed, and highest-priced remaining examples across both sets surfaced four concrete observations:

1. **Rescues are clean, on-color, and sometimes unlock a second paragraph.** Restricting fallback rescue to `p.color == group or p.color in card["colors"]` prevented every cross-color pie break seen during fit-set exploration, while upgrading bodies on cards whose generator fallback had starved `ColorBudget` (e.g., seed 874 `{W}` moving `1/1 → 2/2`, seed 901 `{G}` moving `0/1 → 1/2`, and seed 860 `{U}{U}` in `Mix` moving `0/4 → 3/2`). On two cards per set (such as seed 899 `{R}{G}`), rescuing paragraph 1 freed enough price headroom for paragraph 2 to draw normally from the bank.
2. **Every remaining `+1.00` card at 1/1 is structurally upstream of paragraph drawing.** Across both unseen sets (7,990 creatures), zero non-listed creatures remain above `+1.00` at 1/1, and the 6 and 20 remaining listed creatures above `+1.00` are 1-mana (or 2-mana double-strike flying) frames whose keyword pair (`Flying, vigilance`, `Double strike`, `Trample, menace`) or unbanked 1-drop template (`{G}` ETB Disenchant) leaves no affordable own-color bank entry.
3. **One `Mix` bank hygiene flaw surfaced by bounding `Mix`.** On seed 853 (`{R}`, `Menace, trample`), blocking the `+1.15` spell-damage trigger caused `BoundedOwn` to pick `"Whenever an enchantment you control enters, this creature can attack this turn as though it didn't have defender."`—a paragraph that only makes sense on a creature with defender. Similarly, when `Own` runs out of affordable own-color `dies` triggers at `mv = 1`, it still falls back to another color's `"When this creature dies, exile target card from an opponent's graveyard."` (seeds 874 `{U}`, 865 `{G}`, 870 `{R}`).
4. **Actual-body overshoots drop by ~1.0/100 but still sit at `5.1%` vs `2.0%` in print.** Even with 1/1 overshoots well below print (`0.30%` and `0.55%` vs `1.27%`), `5.07%` and `5.12%` of creatures still exceed `+1.00` after `ColorBudget(2024)` draws their starting power and toughness—pointing to body redrawing and upstream keyword/cost pairing as the next leverage points.

## Recommendation

1. **Adopt `creature_bounded` as the new baseline for offline creature-generation studies.** It passes all thirteen pre-registered criteria on both fresh 40-draft sets, zeroes both `Mix` and listed rewritten tails, brings `E[mv | 1/1] − mv > 0.75` well below 2016–2023 print (`0.30%` and `0.55%` vs `1.27%`), lowers actual-body overshoots by `~1.0` creature per 100, and keeps `bounded`'s census within `0.51` on every common kind.
2. **Next candidate follow-ups (separate offline studies):**
   - **Bank hygiene cleanup:** filter `"as though it didn't have defender"` paragraphs to defender creatures only, fix standalone `X` casing (`deals x damage ... where x is`), and check whether `Own`'s cross-color fallback on `dies` triggers needs a color-pie guard.
   - **Actual-body overshoot gap (`5.1%` vs `2.0%` in print) and upstream 1-drop keyword stacks:** now that rules-text overshoots at 1/1 are below print, the remaining `+1.00` tail comes mostly from `ColorBudget(2024)` body choices and 1-mana two-keyword generator frames (plus set mechanics appended after paragraph pricing).

## Deviations from the plan

- **None in design, parameters, thresholds, or evaluation seeds.** The plan, implementation, and unit tests were committed before any unseen seed in 841–920 was generated (`4f90590`).
- **Determinism check.** The full unseen audit on seeds 841–920 was run twice independently with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 --workers 4`, and the two JSON outputs were verified byte-for-byte identical via `cmp -s`.

## Limits

- **Actual-body overshoots remain above print (`5.07%` / `5.12%` vs `1.98%`).** Bounding rules text at 1/1 cuts actual-body overshoots by almost one creature per 100, but `ColorBudget` body redrawing and set mechanics appended after paragraph drawing account for the remaining gap.
- **Small bank coverage on rare listed families.** `artifact_enchantment_removal` has only 2 distinct kept paragraphs (3 printed instances), leaving 1-mana mono-green ETB Disenchant generator fallbacks unrescuable under `p.mv <= card_mv + 1` and own-color matching.
- **`Mix` bank hygiene.** Defender-only triggers (`"can attack this turn as though it didn't have defender"`) can still land on non-defender creatures, and `Own` falls back to other colors when no affordable own-color `dies` trigger exists at `mv = 1`.
- **Not blind to print, and offline only.** The 2024–June 2025 printed rates were known from earlier studies. Production defaults and `color_power_v2` forecasts remain unchanged, the seven reserved expansions (`ECL, TMT, SOS, MSH, HOB, FRA, TRK`) remain closed, and nothing here measures playtesting.

## Reproduction

```
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_creature_strength --catalog /path/to/atlas/input/tagged.json --out data/creature_strength_v1.json --workers 4
python -m scripts.creature_strength_figures
python -m scripts.frozen_prices
python -m pytest -q tests/test_creature_strength.py tests/test_creature_strength_audit.py tests/test_paragraph_strength.py tests/test_paragraph_strength_audit.py
```

