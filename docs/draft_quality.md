# Arrakis draft plan

Run the offline generator with the [Arrakis design](../design/arrakis.json). Keep the profile seed fixed to draw different cards from the same historical mixture.

```bash
python scripts/run_poc.py --draft-plan arrakis --profile-seed 17 --seed 42 \
  --profile-out profile.json --export-json cards.json
```

The default references are MKM, LTR and HOU. Override them with `--references`. The [historical model](historical_profiles.md) still samples a probabilistic mixture. The draft plan adds calibration, evidence and a bounded revision pass. The existing `--theme` setting still controls creative content. For fixed faction slots, Spice cards and art prompts, use [the Arrakis theme](arrakis_factions.md).

## Read the colors first

Look under `draft_quality.color_evidence` in the profile. For each reference, check `draft_sample` before interpreting an empty list of cards. Printed evidence covers 150 products. Only 26 have matching draft data in this analysis.

- **Card identity.** Keep the front colors and MTGJSON color identity separate. They differ on 2,424 of 36,677 native designs. Rules text and additional faces can change which colors matter.
- **Color strengths.** For each monocolor, measure the share of native nonland commons and uncommons carrying each marker. Report up to five markers present at least twice and above both the historical mean for that color in other products and the pooled rate for the other colors in this set. Products contribute equally to the first baseline. A standout marker indicates what the set emphasizes within a color. Color-pie constraints still apply.
- **Pair roles.** List two-color uncommons as potential signposts. For each side of a pair, consider cards whose front and full identity are that one color. Compare main-deck inclusion among pools containing that card with the pooled rate in the other three pairs sharing the color. This comparison limits the influence of strong cards that every deck plays.
- **Confidence.** Split drafts by a hash of the draft ID. Require at least 50 owners in the pair and 100 in the comparison group, a gap of at least 10 percentage points and separated 95% Wilson intervals. Select the largest passing gap in the first half and repeat the test on the same card in the second half. The profile includes second-half counts and rates. A candidate can fail to qualify through small samples as well as weak preference.

In LTR, both green and blue had six designs tagged for scry out of 30 each. Look up `LTR.pairs.GU`. Chance-Met Elves and Nimrodel Watcher both reward scrying and were much more likely to make green-blue decks. For an original set, this is evidence for distributing payoffs across both colors. Check the availability of enablers separately, especially at common.

Across 260 measured product and pair combinations, 198 had repeatable candidates in both colors, 32 in one and 30 in neither. Only 51 shared a keyword or one of the text patterns in `scripts/color_evidence.py`. Complementary enablers and payoffs can use different words. These observations guide design review. The generator does not automatically assign mechanics to pairs.

## Three-color strategies

To explore a three-color environment, use a historical reference mix with three-color gold cards. For example, this run permits all five wedges.

```bash
python scripts/run_poc.py --draft-plan arrakis --references KTK SNC TDM \
  --three-color WBG WUR UBG WBR URG --profile-seed 17 --seed 42 \
  --profile-out profile.json --export-json cards.json
```

Use any subset of the ten combinations. The shards are WUB (Esper), UBR (Grixis), BRG (Jund), WRG (Naya) and WUG (Bant). The wedges are WBG (Abzan), WUR (Jeskai), UBG (Sultai), WBR (Mardu) and URG (Temur). Input order inside a combination is flexible. Reports normalize triples and splash bases to WUBRG order. The pair graph uses the existing guild keys, so WG, UG and WR correspond to GW, GU and RW.

With `--three-color`, each existing three-color nonland slot draws from the requested combinations before generating its mana cost, abilities and stats. Each combination gets one smoothing count plus its mean number of native three-color commons and uncommons weighted by the sampled historical mixture. Inspect `three_color_probabilities` for the normalized weights. The option sets no minimum number of gold cards or fixing lands. Omit it to retain the original color sampler. Three-color cards get their own archetype labels even when the default sampler is used. Pair signposts still belong to pairs.

### Reading the graph

With either `--references` or `--draft-plan`, the saved profile shows all combinations for each reference in `synergy`. Look at `synergy.KTK.triples.WBG` for deck counts, splash routes, repeated mechanics and card evidence. Compare `synergy.KTK.mechanics.WBG` with `generated_synergy.mechanics.WBG` to see which interactions a sample supports.

The graph connects native nonland commons and uncommons to 12 mechanic families through keywords, text patterns, types and power. A path runs from an enabler through a mechanic to a different payoff card. The front colors of both cards must fit the requested colors. A path counts toward `all_colors_paths` only when the union of those colors spans the combination. In Khans, Abzan Charm can supply counters for Abzan Battle Priest. Two white cards interacting through counters would count only toward the broader path total for WBG.

These are plausible links. Text matching can miss conditional costs, other faces or targets, and the aggregate records cannot establish that two cards were played together. The profiles support design review. Choosing a combination does not automatically implement its historical mechanics.

### Separating a splash from a strategy

A separate pass on the same 26 Premier Draft formats uses the recorded main and splash colors. It finds 324,371 decks with three main colors and no splash, 606,547 with a pair plus exactly one splash and 1,342,187 with exactly two colors and no splash. The first and last groups supply the comparison samples. The middle group records entry routes only. Products without observations have null deck counts.

- **Mechanics.** Count distinct main-deck designs carrying a marker per deck, including zeroes. Compare each combination with the other unsplashed three-color decks in its set. In each half require 100 decks per group, at least 0.25 marked designs per deck, at least 0.15 more than the comparison and at least 1.5 times the comparison. The profile displays second-half values. These markers include evergreen abilities and can reflect ordinary color strengths.
- **Three-color cards.** For a card whose front and full identity are the combination, require the lower 95% Wilson bound for inclusion to exceed 50% in both halves. There were 45 qualifying card and combination observations. Hybrid costs and Lessons are excluded from card tests.
- **Cards available in fewer colors.** Compare inclusion with every constituent pair containing the card's colors. Require 50 owners per group, a gap of at least 10 percentage points against each pair and separate 95% Wilson intervals in both halves. Of 364 replicated preferences, 320 matched mana support markers such as any-color mana, Treasure or basic land search. These are card and combination observations, so one card can appear repeatedly. Colorless cards face all three comparisons. Sparse comparisons stay untested.

## How historical low use affects the generator

The analysis includes 2,145,851 Premier Draft lists. Use one unambiguous first game of the first match, build zero, 40 main-deck cards and two recorded main colors. Splashes are possible. Count each card once per draft, including sideboard copies when measuring ownership. Drafters chose both their cards and colors, so inclusion measures preference and opportunity, without establishing causal power.

1. Screen native nonland commons and uncommons with at least 50 owners in every compatible pair in each half. Exclude Lessons, multicolor hybrid costs and cards with over two front colors. Of 3,632 eligible designs, 278 had an upper 95% Wilson bound below 40% inclusion in every compatible pair in both halves.
2. Preserve cards with multiple faces, land types, Learn, a different full identity or a positive measured opening-hand win difference within pairs. Preserve another 65 with a repeatable preference in the same pair, even when their absolute rate is low.
3. Preserve three more designs with repeatable evidence from three-color decks. Shire Scarecrow, Buried Treasure and Grab the Prize each passed the preference test in at least one combination.
4. Discount each remaining design's contribution to its product, rarity, type and mana bin by 75%. This affects 175 designs. Unmeasured bins keep their original counts. The original snapshot remains intact.
5. After sampling, check cheap duplicates, weak vanilla bodies, unusual body sizes, long rules and narrow answers. Protect rare and mythic cards, lands, multicolor cards, synergy pieces, engines and other specialized designs. Try up to eight alternatives in the same rarity, primary type, color and mana value. Narrow spells can gain cycling. Keep the first qualifying alternative. If none passes, keep the original for review.

The risk model holds out entire products and removes same-name reprints from each training fold. At the 0.20 threshold, only 93 of 354 flagged designs met the low-use rule in the second half. A high score alone never causes replacement. Review `before`, `changes`, `after` and `review` in the profile. Changes in these diagnostics require follow-up with draft and gameplay tests.

## Power and complexity

The comparison group contains 33 expansions released since 2020, including 22 with pace data. The 0–100 values in `intent_100` are selected design targets. They select percentiles of measured proxies across products where evidence exists. Benchmarks include two-mana creature size, cheap interaction, words, recurring or activated effects, synergy tags, upper-tail opening-hand win differences and the share of games lasting seven turns or fewer.

The revision pass uses the reading target for the 90th percentile of words by rarity and separate historical creature size bounds by rarity and mana value. The other benchmarks support review. Strategy, draft depth and memory remain design goals without calibrated estimators. The plan makes no guarantee about game balance.

## Rebuild the snapshots

Generation needs only the bundled files. For an offline rebuild, use the Atlas study directory containing `input/tagged.json`, `input/sets/CODE.json`, and matched `CODE_games.parquet` and `CODE_game_cards.parquet` files under `input`. The aggregation step additionally requires DuckDB. Older exports without match numbers are skipped.

```bash
python scripts/aggregate_draft_pools.py "$ATLAS/input" "$OUT/pools"
python scripts/aggregate_draft_pools.py "$ATLAS/input" "$OUT/exact" --exact-colors
python scripts/build_synergy.py "$ATLAS" "$OUT/exact" "$OUT"
python scripts/fit_draft_quality.py "$ATLAS" "$OUT/pools" "$OUT"
python scripts/color_evidence.py "$ATLAS" "$OUT/pools" "$OUT"
```

The scripts write aggregate snapshots under `data/` and CSV evidence under `$OUT`. They use [MTGJSON](https://mtgjson.com/downloads/all-files/) and [17Lands public datasets](https://www.17lands.com/public_datasets) via the [TrevorJS corpus](https://huggingface.co/datasets/TrevorJS/17lands-corpus). Draft data are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include filtering, splitting, aggregation, tagging and model fitting.
