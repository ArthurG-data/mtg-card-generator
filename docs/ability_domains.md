# Do ability domains carry a cost?

## Plan

First part of issue #46, following the [companion mechanic study](companion_mechanics.md) at `bd2c3be`. That study found that 54 of 86 recent named mechanics have no earlier printed example, so history offers no template for them. This study tests one remedy: group abilities by domain, meaning what the player gets, and let each implementation of a domain carry its own cost. Keep it offline, keep the `color_power_v2` vanilla and keyword forecasts fixed and leave the seven reserved expansions closed.

1. **Fix the domains by hand.** Use cards, bodies, growth, removal, mana, life, combat, timing, recursion, drawback and identity. Assign each of the generator's ten effect tags and every named mechanic in the development sample to one domain by what it gives the player. The per-mechanic averages were already visible when this list was written, so treat the grouping as informed and report it in full.
2. **Measure cost in mana.** For each creature take its printed mana value minus the expected mana value of its body and classic keywords under the frozen layers. Fit those layers on earlier years for each of 2010–19, 2020–23 and 2024–June 2025.
3. **Describe implementations.** Among creatures with exactly one additional ability, report designs and mean extra mana by domain and by how the ability is delivered: on entry, on another trigger, by activation, as a static rule or through a named mechanic.
4. **Test on named mechanics.** Forecast the extra mana of creatures with a named mechanic using only earlier years. Compare treating the mechanic as free, one price for any named mechanic, a price per domain, and a price per mechanic that falls back to its domain when the mechanic is new. Add the mechanic's own printed cost last. Score squared error with paired 90% intervals from reweighting whole printed sets, and separate mechanics that are new in the scored period from mechanics seen before.
5. **Test the relation.** Forecast whether a mechanic stands apart, is tied to the effect or holds it, from the pooled mix, from the domain's mix and from the mechanic's own history.
6. **Decide.** Call domains useful if the domain price beats one price on new mechanics with an interval that excludes zero. Otherwise report the result as inconclusive. Deliver the taxonomy, saved results, tests and graphs.
