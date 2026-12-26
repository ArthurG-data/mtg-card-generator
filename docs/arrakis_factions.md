# Arrakis faction playtest

```bash
python scripts/run_poc.py --theme arrakis --seed 42 --profile-seed 17 \
  --profile-out profile.json --export-json cards.json --export-mse Arrakis.mse-set
```

The [editable template](../design/arrakis_factions.json) includes the first 18 playtest designs, eight additional teaching uncommons, ten shared commons, ten common dual lands and five faction rares. Every pair has a teaching uncommon and a tapped Desert that makes either color. All ten strategies have at least two commons earmarked for use in multiple decks. Each color appears in three factions. Every pair leads to one or two factions.

| Faction | Start | Add | Other approaches | Reward |
|---|---|---|---|---|
| Bene Gesserit | WU | B | UB, WB | Keeper of Possible Roads turns scrying into life drain |
| Imperial court | WB | G | GW, BG | Steward of the Water Tax recovers small creatures after trades |
| House Harkonnen | BR | U | UB, UR | Refinery Director rewards sacrificing artifacts |
| Fremen | RW | G | RG, GW | Leader of the Night Crossing rewards attacking with a group |
| House Atreides | GU | R | RG, UR | Marshal of the Survey turns extra lands into combat protection |

The assignments are design choices for testing. Start with a pair. Check that the deck can function without the faction rare and that the third color offers a reason to pick up fixing. For example, a blue-black player with Filter Salvager and Vault Listener can consider white for scry or red for artifact sacrifice. Screened Observatory and Tribute Hall support the first path. Slag Canal and Sifting Station support the second. Sunken Archive fits both paths.

A Spice token is a colorless artifact with “{1}, Sacrifice this artifact: Scry 1.” It produces no mana. Sacrificing it to another ability does not activate its own ability.

## Generation and limits

The theme automatically uses the [Arrakis draft calibration](draft_quality.md). The profile's `arrakis` section lists the routes, shared picks, fixing, token rules and chosen rares. Use `--three-color WUB UBR` with this theme to include just those two faction rares while keeping all ten pair strategies. To experiment with arbitrary three-color combinations and probabilistic gold slots, use `--draft-plan arrakis` without the theme.

At the default size, the theme locks 51 designs and draws the remaining 198 slots from the historical models. The balance pass can then exchange some of those 198 for support cards of the same rarity. It matches the reserved cards to slots within each rarity using minimum-cost assignment with penalties for changes in type, mana value and colors. The remaining commons and uncommons are monocolor or colorless. Remaining rares and mythics can also be two-color. These restrictions apply only to the Arrakis theme. Historical probabilities describe the initial draw before reservations. The draft screen preserves the reserved designs. Changing the seed changes the surrounding pool.

## Balance and draft density

The [support library](../design/arrakis_balance.json) contains candidate designs, role targets and adjustable coverage thresholds. The generator first runs the ordinary draft screen. It then selects a subset of the sampled cards and library using a mixed-integer optimization. The 51 core cards stay fixed when all factions are active. Each added card replaces a sampled card at the same rarity. The solver gives Spice targets the highest priority, followed by pair coverage. It prefers fewer changes, removing flagged or redundant designs and keeping the common and uncommon color counts near the blueprint. Seeded variation lets similar options rotate.

The Spice goals come from the 249-card blueprint. The minimum role counts are initial design choices for playtesting. Both are soft objectives so smaller sets can still generate. Inspect `arrakis.balance.after.spice_deviation` and `arrakis.balance.after.shortages` in the saved profile. Empty objects mean the pass met all goals. The reported quality flags are recomputed after selection.

| Rarity | Create Spice | Use Spice | Both |
|---|---:|---:|---:|
| Common | 14 | 4 | 1 |
| Uncommon | 10 | 7 | 2 |
| Rare | 7 | 4 | 1 |
| Mythic | 1 | 1 | 0 |

A conditional source counts once. A use rewards holding Spice, sacrifices an artifact or rewards an artifact sacrifice. The prototype treats passive generic artifact ownership and sacrificing only the card itself as separate effects. Both counts the intersection. A card that pays off scry can indirectly benefit from Spice without counting as a use.

For each pair, the audit reads the printed text of nonlegendary commons and uncommons that fit its colors. It leaves out all ten teaching uncommons. It asks for at least four enablers including two commons, two payoffs including a common and one monocolor payoff in each color, six Spice sources, five early creatures, four forms of interaction including two at mana value three or less, and one dual land. Colorless support is shared. A single design can satisfy several roles.

| Pair | Enabler screen | Payoff screen |
|---|---|---|
| WU | Scry or a Spice source | A trigger when you scry |
| UB | A Spice source | Holding Spice |
| BR | A Spice source or a self-sacrificing artifact | Sacrificing artifacts |
| RG | Power four or greater | A power threshold |
| GW | An early creature or token maker | Another creature entering |
| WB | Tokens or early creatures with entry or death text | Creature deaths |
| UR | A cheap spell | The second spell each turn |
| BG | Mill, surveil or discard | Recovery from your graveyard |
| RW | Early creatures or tokens | Attacking as a group |
| GU | Putting extra lands into play | Lands entering |

The report estimates exposure for 24 independent packs with ten commons and four uncommons drawn without replacement per pack. The upper slots are 21 rares and three mythics per pod. `expected_per_pod` is the expected number of copies opened at the table. `absent_from_pod` is the probability of seeing none at the table. Neither metric accounts for competition between players. Interaction includes temporary answers. The screens cannot estimate win rates, prove that a combo works or account for every possible rules wording. Art fields remain prompts and the sample omits flavor text.
