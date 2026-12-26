# Historical profiles

The generator can mix several historical references, then draw one set of probabilities for a whole expansion. Without `--references` or a [draft plan](draft_quality.md), the original sampling path runs unchanged.

```bash
python scripts/run_poc.py --references MKM LTR HOU --reference-share 0.60 \
  --profile-seed 17 --seed 42 --role-analogue MKM:Clues \
  --profile-out out/profile.json --export-json out/cards.json
```

Use the profile to review a design direction before committing to cards. The two seeds answer different questions.

- Keep the profile seed and change the card seed to redraw individual cards from the same probabilities. The profile seed defaults to the card seed.
- Change just the profile seed to explore another historical mix. The type and curve probabilities change together. Resampling a type can also change subsequent card draws.
- Raise the reference share toward 1 to stay near the selected sets. At 1 the historical mix is fixed and individual cards still vary. At 0 the reference codes select peer groups only.
- Choose a separate role example such as `KLD:Energy`, `LTR:Food` or `HOU:Deserts`. Use quotes around a link containing spaces. The independent role draw has no effect on the card stream. Omit the option to skip this estimate.

The Phase 4 `--theme` still controls the creative setting. Selecting a historical product changes the type and mana distributions. It does not import historical characters, names, artwork, mechanics or strategy guarantees. The existing `--run-report` benchmark generates its own sample. Inspect `--profile-out` for this run.

## Reading the output

`product_weights` contains the realized mixture. The `type_probabilities` and `mana_probabilities` tables drive card generation before colors, stats and rules. Compare `generated_type_counts` against the probability table by rarity. Sampling variation is expected. Rarity totals still come from RarityModel.

`expected_features`, `sampled_features`, `peer_covariance` and `draw_covariance` use `feature_order`. The first five entries measure the share of nonbasic pack slots occupied by front creatures, early front creatures (mana value at most two), creature-answer wording, fixing lands and multicolor fronts. They overlap. The final two are mean nonland mana value and cleaned rules words per nonbasic slot. These are descriptive historical estimates. They are not measurements of the newly generated cards. In particular, the new model does not directly set interaction or fixing counts.

The optional `roles` object uses the order in `signals`. For `MKM:Clues`, A is a Clue source and B is a Clue-compatible use, including selected artifact sacrifice effects. Add `both` to `a_only` for the total number of sources and to `b_only` for total uses. Count the intersection once when calculating occupied slots. These budgets do not reserve cards, account for existing prototypes or simulate pack collation. A design with both markers may still need outside support.

## How the sampling works

1. Each eligible product has one vote. Start with equal weights and partially pool toward the product family, then the draft or play recipe within that family. At each step add eight parent-product equivalents to the matching products. Average the resulting peer weights across the selected references.
2. Draw one Dirichlet vector with parameters 1.5 times the peer weights. Mix it with equal weights on the explicit references. The default share reserved for references is 60%. Peers may include those same products. One vector drives every feature, rarity and conditional type table. For share s, the covariance of the mixed feature vector is the weighted peer population covariance times `(1 − s)² / (1 + 1.5)`. This preserves empirical correlation even when columns measure different quantities.
3. Within each product, smooth the type counts for each rarity with eight designs from the existing primary model. Smooth mana bins within each rarity and type in the same way using the existing mana model. Respect zero-probability masks. A missing cell falls back to the fitted base model. Mix these conditional distributions using the sampled vector. The 6+ tail keeps the base model's sampler.
4. For a role analogue, count the four mutually exclusive A/B outcomes by rarity. Add eight examples in the proportions observed across that product's rarities. Draw Dirichlet probabilities on the supported outcomes and sample a multinomial budget for each rarity. Combinations absent across the whole example remain absent. The markers and their counts are proxies for design intent. A zero may reflect sparse data.

The reference share, concentrations and pooling strengths are initial design choices. Empirical counts, peer frequencies and covariance come from the snapshot. Smoothing toward existing models and averaging products can moderate unusually extreme sets.

## Evidence and limits

Run `python scripts/evaluate_limited_atlas.py` to leave each of 150 products out of its own training pool. Compare hierarchical peer weights with uniform global weights using exactly the remaining products. The marginal continuous ranked probability score integrates squared CDF error. Joint log loss in nats scores type and mana bin together within rarity, using half a design of uniform smoothing per table. Lower scores are better. The evaluation gives products equal weight and excludes the saved generator models and user-selected anchors. It tests the peer prior only. It cannot establish card quality, game balance, or how accurately the final mix fits an unseen theme.

In the bundled snapshot, pooling improved the marginal score for interaction, fixing, multicolor, mean nonland mana value and rules length. Scores for creatures and early bodies were slightly worse. Joint log loss was 2.9941 with pooling and 2.9990 with equal weights. The difference is small. Reprints, related blocks and era effects limit independence. This is a leave-one-product-out check, not a forecast of future releases.

## Data and refresh

[The bundled snapshot](../data/limited_atlas_v1.jsonl) holds one aggregate record per product from the Limited Atlas study, derived from [MTGJSON AllPrintings](https://mtgjson.com/downloads/all-files/) dated 25 December 2026. The archive SHA-256 is `cba8be66f3ef7cfba63a93c0acd26d63b46b253cb1e17724293faba199f779a3`. The model needs no database, 17Lands records, raw card text or network connection.

Of the 185 products, 151 have draft or play recipes in expansion, core, masters or draft innovation. Mystery Booster has no native designs under its own code, leaving 150 eligible for composition. All products remain available for role lookup where native examples exist. Pack observations include bonus sheets. Composition and role tables count 44,421 supported native nonbasic designs across all 185 products after excluding special rarities and unsupported front types. They assign one primary type using the generator's type priority. An eligible front can carry markers on another face.

To refresh from a local study, run `python scripts/build_limited_atlas.py /path/to/atlas --output candidate.jsonl`. The builder expects the study's intermediate `input/tagged.json` and exported `output/sets.csv` and `output/networks.csv`. The intermediate is only needed for rebuilding. Review changes to role definitions and coverage and rerun evaluation before replacing the versioned snapshot. `--refit` updates the original generator models independently.
