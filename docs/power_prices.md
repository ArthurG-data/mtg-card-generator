# Can progressively cheaper power improve mana forecasts?

## Plan

Test the [observed power prices](mana_threshold.md) on the same chronological splits as the [locked hybrid](mana_stats.md). This is an offline development comparison. Preserve the generator, locked implementation and seven reserved sets. These development periods have been studied previously.

- Change only power in the vanilla fit, including its green term. Keep toughness linear. Apply the transformation to training and query bodies. Use real stats in the subsequent keyword and ability fits. Refit every layer using only earlier cards. Verify that the linear replay matches the saved baseline and compare the earlier single bend and empirical neighbors too.
- Compare five fixed concave shapes. Try three logarithms of one plus power divided by 6, 2 or 0.5, normalized to equal two at two power and to span two units from one to three. Two more curves stay linear through two or three power and then use a logarithm with continuous slope, on scales of two and one respectively. These transformations never decrease. Coefficients are learned from vanilla cards alone.
- Select by lowest full-card ranked probability score (RPS) on 2020–23 alone. The main comparison is that choice against the lock in 2024–June 2025. Report absolute error, signed bias, paired 90% intervals resampling sets and the effect of leaving out individual sets. Show 2010–19 separately.
- Compare vanilla, simple keyword and other designs, power zero, one to three, four to five and six or higher. Check P+T at most ten separately from larger creatures, and remove the 12/8. Compare green to other monocolor designs. Probe vanilla price increments at constant toughness across colors. Check that differences survive the later layers before recommending any model change.
