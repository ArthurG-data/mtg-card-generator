# How much starting body do landcycling and affinity cost?

## Plan

Use the [alternative-use study](mana_flexibility.md) and pinned development sample. Keep the generator and locked mana model unchanged. The comparison measures printed design choices. The available game tables record draws and deck contents but lack spell-by-spell mana payments.

1. Compare six-mana common landcyclers against six-mana commons without a recognized cheaper route. For affinity use four through seven mana, both rarities. Exclude the card with both mechanisms. Remove the focal rules line and its keyword metadata before measuring other abilities. Keep fixed starting counters exactly once.
2. First match printed mana value, exact colored symbols, frame and rarity. Average comparison cards within each match, giving each target one vote. Show the loss of coverage when adding set or product family. Then adjust for set, printed mana value, frame, color, colored symbol count, rarity and remaining rules. Measure differences in starting power, toughness and their sum. Repeat without rules controls and with each target set omitted. Repeat for all recent landcyclers and for affinity through nine mana.
3. For each mechanism, train the [quadratic body forecast](mana_tiers.md) only on earlier comparison cards at mana values one through seven, starting in 2010. Compare predictions at printed cost and one, two or three mana lower, never below the colored-symbol minimum or one. Choose the offset minimizing mean squared P+T error in 2020–23, favoring smaller offsets on ties. Freeze it for 2024–June 2025 and compare with printed cost on the same later targets. Also check the separate mana budgets and compare errors on ordinary cards. A better offset would estimate a design equivalent, not the mana paid during games.

The late sample contains 11 landcyclers and six affinity cards before the six-mana restriction. Results are exploratory. Do not use the seven reserved sets or reselect offsets on the later period.
