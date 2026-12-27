# Is six mana a distinct creature budget?

## Comparison plan

Start from printed mana value and forecast the starting body and rules. This reverses the [earlier pricing question](mana_access.md). Use original common and uncommon creatures at one through seven mana from the pinned development catalogue. Only 16 recent creatures cost eight or more. Count fixed entry counters once and keep later triggers in the rules.

- Measure starting power plus toughness (P+T), the number of distinct recognized keywords and effect types, and P+T after holding recognized rules and amounts fixed. The count includes drawbacks and omits unrecognized effects. It measures variety, not strength. The rules-adjusted body is a proxy for the budget at a common mix of abilities.
- Compare the adjusted gain from five to six with the average gains from four to five and from six to seven. This contrast is zero for any quadratic curve. Also compare six with the midpoint of five and seven to check for a local bump. Account for set, frame, rarity, colored symbol count and color. Report approximate 95% intervals clustered by set. Repeat for the 2010s, one colored symbol only, sets containing all three costs from five to seven, and after excluding recognized cycling or cost reductions.
- Compare linear, quadratic and cubic curves with a quadratic plus a six-only bonus, a quadratic plus a step at six and above, and seven separate budgets. Fit the same other features, with seven-year half-life, separately for each outcome. Six-only and step coefficients are free to go negative. Do not tune on later sets.
- Primary predictive checks are mean squared error of rules-adjusted P+T for separate budgets versus a quadratic across all costs, and for the six-only term versus a quadratic at six mana. Check the cubic too. Train on earlier years for 2020–23 and 2024–June 2025. Use the latter as the main check. Separately train through June 2025 and check EOE, SPM and TLA together. These three expansions were opened previously. All seven final sets stay closed.

The comparison can identify patterns in printed designs and test whether a slot table helps predict later designs. Integer prices alone cannot distinguish a deliberate tier from every possible smooth curve.
