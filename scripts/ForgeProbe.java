// Run in source-file mode against the unmodified desktop JAR. No engine classes are vendored.
import forge.GuiDesktop;
import forge.gui.GuiBase;
import forge.model.FModel;
import forge.deck.io.DeckSerializer;
import forge.game.*;
import forge.game.ability.AbilityKey;
import forge.game.ability.AbilityUtils;
import forge.game.card.Card;
import forge.game.card.CardCollection;
import forge.game.card.CounterEnumType;
import forge.game.combat.CombatUtil;
import forge.game.player.*;
import forge.game.trigger.Trigger;
import forge.game.zone.ZoneType;
import forge.player.GamePlayerUtil;
import java.io.File;
import java.util.*;

class ForgeProbe {
    static void require(boolean ok, String message) {
        if (!ok) throw new IllegalStateException(message);
    }

    static String edition;
    static Player player;
    static Game game;
    static final Map<String, String> duals = new HashMap<>();

    static Card card(String name) {
        var paper = FModel.getMagicDb().getCommonCards().getCard(name + " " + edition, edition);
        require(paper != null && paper.getRules().isCustom(), "Missing " + name);
        return Card.fromPaperCard(paper, player);
    }

    static Card enter(Card c) {
        player.getZone(ZoneType.Hand).add(c);
        return game.getAction().moveToPlay(c, player, null, AbilityKey.newMap());
    }

    static Trigger watched(Card c, String action) {
        var trigger = c.getTriggers().stream()
            .filter(t -> action.equals(t.getParam("Execute"))).findFirst().orElseThrow();
        require(trigger.zonesCheck(player.getZone(ZoneType.Battlefield)), "Missing field trigger");
        for (ZoneType type : List.of(ZoneType.Hand, ZoneType.Library, ZoneType.Graveyard, ZoneType.Exile)) {
            require(!trigger.zonesCheck(player.getZone(type)), c.getName() + " triggers in " + type);
        }
        if (Set.of("Cistern Keeper", "Tithe Assessor", "Quota Overseer").contains(
                c.getName().replace(" " + edition, ""))) {
            require(trigger.limitByActivations(2) == 1, "Expected once per turn on " + c.getName());
        }
        return trigger;
    }

    static void checkCounter(boolean canPay) {
        Player opponent = game.getPlayers().get(1);
        if (canPay) {
            for (int i = 0; i < 2; ++i) {
                Card island = Card.fromPaperCard(FModel.getMagicDb().getCommonCards().getCard("Island"), opponent);
                opponent.getZone(ZoneType.Hand).add(island);
                game.getAction().moveToPlay(island, opponent, null, AbilityKey.newMap());
            }
        }
        Card creature = Card.fromPaperCard(FModel.getMagicDb().getCommonCards()
            .getCard("Cartridge Hauler " + edition, edition), opponent);
        opponent.getZone(ZoneType.Hand).add(creature);
        var spell = creature.getFirstSpellAbility();
        spell.setActivatingPlayer(opponent);
        game.getAction().moveToStack(creature, spell);
        game.getStack().add(spell);
        var counter = card("Mist Current").getFirstSpellAbility();
        counter.setActivatingPlayer(player);
        var target = game.getStack().peekAbility();
        require(target != null && counter.canTarget(target), "Mist Current needs a spell target");
        counter.getTargets().add(target);
        AbilityUtils.resolve(counter);
        require((game.getStack().getInstanceMatchingSpellAbilityID(target) != null) == canPay,
                "Unexpected counter result with payment available = " + canPay);
        if (canPay) {
            require(opponent.getZone(ZoneType.Battlefield).getCards().stream().filter(Card::isTapped).count() == 2,
                    "Two mana should have been paid");
        }
    }

    static void checkDecks(String[] args) {
        GuiBase.setInterface(new GuiDesktop());
        FModel.initialize(null, null);
        edition = args[0];
        var translatedNumbers = Arrays.asList(System.getProperty("translatedNumbers", "").split(","));
        List<RegisteredPlayer> seats = new ArrayList<>();
        for (String deckName : Arrays.copyOfRange(args, 3, args.length)) {
            var deck = DeckSerializer.fromFile(new File(System.getProperty("user.home"),
                ".forge/decks/constructed/" + deckName + ".dck"));
            require(deck != null && deck.getMain().countAll() == 40, "Deck size " + deckName);
            for (var entry : deck.getMain()) {
                var pc = entry.getKey();
                String name = pc.getName();
                String number = "-";
                if (!List.of("Plains","Island","Swamp","Mountain","Forest").contains(name)) {
                    require(pc.getRules().isCustom() && pc.getEdition().equals(edition), "Unexpected edition " + name);
                    number = pc.getCollectorNumber();
                    if (args[2].equals("draft")) {
                        String baseName = name.substring(0, name.length() - edition.length() - 1);
                        if (translatedNumbers.contains(number)) {
                            String text = pc.getRules().getOracleText().replace("\r", "").replace("\\n", "\n");
                            translated.put(text, baseName);
                        }
                        else drafted.add(baseName);
                    }
                    if (args[2].equals("pairs") && pc.getRules().getType().isLand()) {
                        require(duals.put(deckName, name.substring(0, name.length() - edition.length() - 1)) == null,
                                "More than one dual in " + deckName);
                    }
                }
                System.out.println("LOADED\t" + deckName + "\t" + name + "\t" + number + "\t" + entry.getValue());
            }
            if (seats.size() == 2) continue; // Controlled positions only need two players.
            var seat = new RegisteredPlayer(deck);
            seat.setPlayer(GamePlayerUtil.createAiPlayer(deckName, seats.size()));
            seats.add(seat);
        }
        game = new Match(new GameRules(GameType.Constructed), seats, "Probe").createGame();
        game.setNoGUIUser();
        game.setAge(GameStage.Play);
        player = game.getPlayers().get(0);
        game.getPhaseHandler().setPlayerTurn(player);
        for (Player p : game.getPlayers()) p.setLife(20, null);
    }

    static void checkLands(boolean pilot) {
        Card planner = enter(card("Dew Basin Planner"));
        Trigger second = watched(planner, "Landfall");
        if (pilot) {
            watched(card("Sand Plume Skater"), "Landfall");
            watched(card("Basin Prowler"), "Landfall");
        }
        Card dual = enter(card("Dew Catchment"));
        require(dual.isTapped(), "Dual did not enter tapped");
        require(!second.requirementsCheck(game), "First land incorrectly enabled Planner");
        Card surveyor = enter(card("Root Surveyor"));
        var extraLand = watched(surveyor, "Arrive").ensureAbility();
        extraLand.setActivatingPlayer(player);
        require(extraLand.hasParam("Optional"), "Surveyor must allow declining");
        AbilityUtils.resolve(extraLand);
        require(!second.requirementsCheck(game), "No extra land should leave Planner inactive");
        player.getZone(ZoneType.Hand).add(Card.fromPaperCard(FModel.getMagicDb().getCommonCards().getCard("Island"), player));
        AbilityUtils.resolve(extraLand);
        require(player.getZone(ZoneType.Battlefield).getCards().stream()
            .anyMatch(c -> c.getName().equals("Island") && c.isTapped()), "Surveyor did not place tapped land");
        require(second.requirementsCheck(game), "Second land did not enable Planner");
        var reward = second.ensureAbility();
        reward.setActivatingPlayer(player);
        reward.getTargets().add(surveyor);
        AbilityUtils.resolve(reward);
        require(surveyor.getNetPower() == 2, "Planner did not add a counter");
        enter(Card.fromPaperCard(FModel.getMagicDb().getCommonCards().getCard("Forest"), player));
        require(!second.requirementsCheck(game), "Third land incorrectly enabled Planner");
    }

    static void checkScry() {
        Trigger scry = watched(enter(card("Veil Reader")), "Soar");
        for (int i=0; i<4; i++) player.getZone(ZoneType.Library).add(
            Card.fromPaperCard(FModel.getMagicDb().getCommonCards().getCard("Island"), player));
        int hand = player.getZone(ZoneType.Hand).size();
        var bearings = card("Check the Bearings").getFirstSpellAbility();
        bearings.setActivatingPlayer(player);
        AbilityUtils.resolve(bearings);
        require(player.getZone(ZoneType.Hand).size()==hand+1, "Bearings did not draw");
        require(scry.requirementsCheck(game), "First scry did not enable Reader");
        AbilityUtils.resolve(bearings);
        require(!scry.requirementsCheck(game), "Second scry incorrectly enabled Reader");
    }

    static void checkSpice(String tokenId, boolean pilot) {
        Card lookout = enter(card("Cistern Lookout"));
        Card hauler = enter(card(pilot ? "Cartridge Hauler" : "Filter Salvager"));
        var token = FModel.getMagicDb().getAllTokens().getToken(tokenId, edition);
        require(token != null && token.getName().equals("Spice") && token.getRules().isCustom(), "Missing Spice");
        var create = watched(hauler, "Arrive").ensureAbility();
        create.setActivatingPlayer(player);
        AbilityUtils.resolve(create);
        Card spice = player.getZone(ZoneType.Battlefield).getCards().stream()
            .filter(c -> c.isToken() && c.getName().equals("Spice")).findFirst().orElseThrow();
        var use = spice.getSpellAbilities().stream().filter(a -> "1".equals(a.getParam("ScryNum"))).findFirst().orElseThrow();
        require(spice.isArtifact() && use.isActivatedAbility(),
                "Spice must be an artifact with scry 1");
        game.getAction().checkStaticAbilities();

        require(lookout.hasKeyword("Flying") && lookout.getNetPower()==2 && (!pilot || hauler.getNetPower()==3), "Missing Spice bonus");
        player.getZone(ZoneType.Battlefield).remove(spice);
        game.getAction().checkStaticAbilities();
        require(!lookout.hasKeyword("Flying") && lookout.getNetPower()==1 && hauler.getNetPower()==2, "Stale Spice bonus");
        int count = player.getScryThisTurn();
        use.setActivatingPlayer(player);
        AbilityUtils.resolve(use);
        require(player.getScryThisTurn() == count+1, "Spice did not scry");

    }

    static void checkDuals() {
        for (var entry : duals.entrySet()) {
            Card land = enter(card(entry.getValue()));
            require(land.isTapped(), "Untapped " + land.getName());
            for (var ability : land.getManaAbilities()) ability.setActivatingPlayer(player);
            for (String color : List.of("W", "U", "B", "R", "G", "C")) {
                boolean produces = land.getManaAbilities().stream().anyMatch(a -> a.canProduce(color));
                require(produces == entry.getKey().contains(color), "Wrong mana " + land.getName() + " " + color);
            }
        }
        require(duals.size() == 10, "Expected a dual land for each pair");
    }

    static void checkCombat() {
        Card small = enter(card("Ration Courier"));
        Card big = enter(card("Burrowing Colossus"));
        Card keeper = enter(card("Cistern Keeper"));
        Trigger grow = watched(keeper, "Reward");
        Trigger drum = watched(enter(card("Drumline Pathfinder")), "Reward");
        var event = AbilityKey.newMap();
        event.put(AbilityKey.Destination, "Battlefield");
        event.put(AbilityKey.Card, keeper);
        require(!grow.performTest(event) && !drum.performTest(event), "Unexpected self or low-power trigger");
        event.put(AbilityKey.Card, big);
        require(grow.performTest(event) && drum.performTest(event), "Missing creature trigger");
        var pump = grow.ensureAbility();
        pump.setActivatingPlayer(player);
        require(!pump.canTarget(keeper) && pump.canTarget(small), "Keeper target restriction");
        pump.getTargets().add(small);
        AbilityUtils.resolve(pump);
        require(small.getNetToughness() == 3, "Keeper bonus");
        Trigger ridge = watched(enter(card("Ridge Ambusher")), "Reward");
        var attack = AbilityKey.newMap();
        attack.put(AbilityKey.AttackingPlayer, player);
        attack.put(AbilityKey.Attackers, new CardCollection(small));
        require(!ridge.performTest(attack), "Single attacker triggered Ambusher");
        attack.put(AbilityKey.Attackers, new CardCollection(List.of(small, big)));
        require(ridge.performTest(attack), "Two attackers should trigger Ambusher");
        var evade = ridge.ensureAbility();
        evade.setActivatingPlayer(player);
        require(evade.canTarget(small) && !evade.canTarget(big), "Ambusher power restriction");
        require(CombatUtil.canBlock(small), "Courier should be able to block");
        evade.getTargets().add(small);
        AbilityUtils.resolve(evade);
        require(!CombatUtil.canBlock(small), "Courier still able to block");
    }

    static void checkSacrificeAndDeath() {
        Card courier = enter(card("Ration Courier"));
        Trigger quota = watched(enter(card("Quota Overseer")), "Reward");
        Trigger tithe = watched(enter(card("Tithe Assessor")), "Reward");
        var event = AbilityKey.newMap();
        event.put(AbilityKey.Player, player);
        event.put(AbilityKey.Card, courier);
        require(!quota.performTest(event), "Nonartifact enabled Overseer");
        event.put(AbilityKey.Card, enter(card("Sealed Field Kit")));
        require(quota.performTest(event), "Artifact failed to enable Overseer");
        var reward = quota.ensureAbility();
        reward.setActivatingPlayer(player);
        reward.getTargets().add(courier);
        AbilityUtils.resolve(reward);
        require(courier.hasKeyword("Menace") && courier.getNetPower() == 3, "Overseer pump");
        var death = AbilityKey.newMap();
        death.put(AbilityKey.Origin, "Battlefield");
        death.put(AbilityKey.Destination, "Graveyard");
        death.put(AbilityKey.CardLKI, tithe.getHostCard());
        require(!tithe.performTest(death), "Assessor drained for itself");
        death.put(AbilityKey.CardLKI, courier);
        require(tithe.performTest(death), "Assessor missed another creature");
        var drain = tithe.ensureAbility();
        drain.setActivatingPlayer(player);
        AbilityUtils.resolve(drain);
        require(player.getLife() == 21 && game.getPlayers().get(1).getLife() == 19, "Assessor life swing");
    }

    static void checkSecondSpell() {
        Trigger engineer = watched(enter(card("Separator Engineer")), "Reward");
        Trigger listener = watched(enter(card("Vault Listener")), "Reward");
        require(!listener.requirementsCheck(game), "Listener active without Spice");
        for (int n = 1; n <= 3; n++) {
            var spell = card("Filter Salvager").getFirstSpellAbility();
            spell.setActivatingPlayer(player);
            game.getStack().getSpellsCastThisTurn().add(spell);
            var event = AbilityKey.newMap();
            event.put(AbilityKey.Activator, player);
            event.put(AbilityKey.SpellAbility, spell);
            require(engineer.performTest(event) == (n == 2), "Engineer on spell " + n);
        }
        var create = engineer.ensureAbility();
        create.setActivatingPlayer(player);
        AbilityUtils.resolve(create);
        require(listener.requirementsCheck(game), "Listener missed Engineer's Spice");
        var loot = listener.ensureAbility();
        loot.setActivatingPlayer(player);
        int hand = player.getCardsIn(ZoneType.Hand).size();
        int deck = player.getCardsIn(ZoneType.Library).size();
        int grave = player.getCardsIn(ZoneType.Graveyard).size();
        AbilityUtils.resolve(loot);
        require(player.getCardsIn(ZoneType.Library).size() == deck - 1 &&
                player.getCardsIn(ZoneType.Hand).size() == hand &&
                player.getCardsIn(ZoneType.Graveyard).size() == grave + 1, "Listener draw and discard");
    }

    static void checkRecovery() {
        var library = player.getZone(ZoneType.Library);
        Card cheap = card("Filter Salvager");
        library.add(cheap, 0);
        library.add(card("Burrowing Colossus"), 0);
        var recover = watched(enter(card("Basin Reclaimer")), "Arrive").ensureAbility();
        recover.setActivatingPlayer(player);
        int before = library.size();
        AbilityUtils.resolve(recover);
        require(library.size() == before - 2, "Reclaimer mill count");
        require(player.getCardsIn(ZoneType.Hand).contains(cheap), "Reclaimer missed newly milled card");
    }

    // A different pair of seats may omit any of these designs.
    static final Set<String> drafted = new HashSet<>();
    // Look up new translations by their full rules, never by a reused name.
    static final Map<String,String> translated = new HashMap<>();

    static void checkCost(String name) {
        for (boolean paid : List.of(false, true)) {
            Card source = card(name);
            player.getZone(ZoneType.Hand).add(source);
            var spell = source.getFirstSpellAbility();
            spell.setActivatingPlayer(player);
            var choices = GameActionUtil.getOptionalCostValues(spell);
            require(choices.size() == 1, "Expected one optional artifact cost");
            if (paid) spell = GameActionUtil.addOptionalCosts(spell, choices);
            Card target = enter(card("Root Surveyor"));
            int before = target.getNetToughness();
            spell.getTargets().add(target);
            AbilityUtils.resolve(spell);
            require(target.getNetToughness() == before - (paid ? 4 : 2),
                    "Unexpected reduction with optional cost selected = " + paid);
        }
        System.out.println("CHECK optional cost selection changes reduction");
    }

    static void checkVehicle(String name) {
        Card vehicle = enter(card(name));
        require(vehicle.isArtifact() && !vehicle.isCreature(), "Vehicle should start as a noncreature");
        var crew = vehicle.getSpellAbilities().stream().filter(a -> a.isCrew()).findFirst().orElseThrow();
        crew.setActivatingPlayer(player);
        AbilityUtils.resolve(crew);
        require(vehicle.isCreature() && vehicle.hasKeyword("Trample"), "Crew did not animate vehicle");
        System.out.println("CHECK Vehicle animation");
    }

    static void checkAura(String name) {
        Card target = enter(card("Root Surveyor"));
        Card aura = card(name);
        var spell = aura.getFirstSpellAbility();
        spell.setActivatingPlayer(player);
        require(spell.canTarget(target) && CombatUtil.canBlock(target), "Aura target");
        require(!target.getTriggers().isEmpty(), "Need a creature with a triggered ability");
        player.getZone(ZoneType.Hand).add(aura);
        spell.getTargets().add(target);
        game.getAction().moveToStack(aura, spell);
        AbilityUtils.resolve(spell);
        aura = game.getCardState(aura, null);
        game.getAction().checkStaticAbilities();
        require(aura.getEnchantingCard() == target && !CombatUtil.canBlock(target) &&
                target.getTriggers().isEmpty(), "Aura must remove abilities and prevent blocking");
        game.getAction().moveToGraveyard(aura, null);
        game.getAction().checkStaticAbilities();
        require(CombatUtil.canBlock(target) && !target.getTriggers().isEmpty(), "Aura removal");
        System.out.println("CHECK Aura restriction and removal");
    }

    static void checkFight(String name) {
        Card mine = enter(card("Root Surveyor"));
        Card theirs = opposingCreature("Ration Courier");
        var spell = card(name).getFirstSpellAbility();
        spell.setActivatingPlayer(player);
        var other = spell.getSubAbility();
        require(spell.canTarget(mine) && !spell.canTarget(theirs) &&
            other.canTarget(theirs) && !other.canTarget(mine), "Fight controller restrictions");
        spell.getTargets().add(mine);
        other.getTargets().add(theirs);
        AbilityUtils.resolve(spell);
        require(mine.getDamage() == theirs.getNetPower() && theirs.getDamage() == mine.getNetPower(),
                "Fight did not deal reciprocal damage");
        System.out.println("CHECK fight targets and damage");
    }

    static void checkImpulse(String name) {
        Card source = enter(card(name));
        var ability = source.getSpellAbilities().stream().filter(a -> a.isActivatedAbility()).findFirst().orElseThrow();
        ability.setActivatingPlayer(player);
        var library = player.getZone(ZoneType.Library);
        Card top = library.get(0);
        int before = library.size();
        AbilityUtils.resolve(ability);
        game.getAction().checkStaticAbilities();
        Card exiled = player.getCardsIn(ZoneType.Exile).stream().filter(c -> c.equals(top)).findFirst().orElseThrow();
        require(library.size() == before - 1 && !exiled.mayPlay(player).isEmpty(),
                "Missing permission to play top card from exile");
        System.out.println("CHECK top card exile and play permission");
    }

    static void checkLoot(String name) {
        Card source = enter(card(name));
        require(source.isEnchantment() && !source.isInstant(), "Upkeep effect must be an enchantment");
        var ability = watched(source, "Trigger0").ensureAbility();
        ability.setActivatingPlayer(player);
        int hand = player.getCardsIn(ZoneType.Hand).size();
        int library = player.getCardsIn(ZoneType.Library).size();
        int grave = player.getCardsIn(ZoneType.Graveyard).size();
        AbilityUtils.resolve(ability);
        require(player.getCardsIn(ZoneType.Hand).size() == hand &&
                player.getCardsIn(ZoneType.Graveyard).size() == grave + 1 &&
                player.getCardsIn(ZoneType.Library).size() == library - 1, "Upkeep draw and discard");
        System.out.println("CHECK translated enchantment draw and discard");
    }

    static void checkGoblin(String name) {
        var make = watched(enter(card(name)), "Trigger0").ensureAbility();
        make.setActivatingPlayer(player);
        AbilityUtils.resolve(make);
        require(player.getCardsIn(ZoneType.Battlefield).stream().anyMatch(c ->
            c.isToken() && c.getType().hasSubtype("Goblin") && c.getColor().hasRed()
            && c.getNetPower() == 1 && c.getNetToughness() == 1), "Goblin token");
        System.out.println("CHECK red Goblin token");
    }

    static void checkTranslations() {
        if (translated.isEmpty()) return;
        String loot = translated.get("At the beginning of your upkeep, draw a card, then discard a card.");
        if (loot != null) checkLoot(loot);
        String goblin = translated.get("When this creature enters, create a 1/1 red Goblin creature token.");
        if (goblin != null) checkGoblin(goblin);
        String vehicle = translated.get("Trample\nCrew 2");
        if (vehicle != null) checkVehicle(vehicle);
        String impulse = translated.get("{2}{R}, {T}: Exile the top card of your library. Until the end of your next turn, you may play that card.");
        if (impulse != null) checkImpulse(impulse);
        if (!drafted.contains("Root Surveyor")) return;
        String cost = translated.get("As an additional cost to cast this spell, you may sacrifice an artifact.\nTarget creature gets -2/-2 until end of turn. If the additional cost was paid, it gets -4/-4 until end of turn instead.");
        if (cost != null) checkCost(cost);
        String aura = translated.get("Enchant creature\nEnchanted creature loses all abilities and can't attack or block.");
        if (aura != null) checkAura(aura);
        String fight = translated.get("Target creature you control fights target creature you don't control.");
        if (fight != null && drafted.contains("Ration Courier")) checkFight(fight);
    }


    static Card opposingCreature(String name) {
        Player opponent = game.getPlayers().get(1);
        Card other = Card.fromPaperCard(FModel.getMagicDb().getCommonCards()
            .getCard(name + " " + edition, edition), opponent);
        opponent.getZone(ZoneType.Hand).add(other);
        return game.getAction().moveToPlay(other, opponent, null, AbilityKey.newMap());
    }

    static void checkDraftStun() {
        Card other = opposingCreature("Frost Weaver");
        Card weaver = enter(card("Frost Weaver"));
        var tap = watched(weaver, "Trigger0").ensureAbility();
        tap.setActivatingPlayer(player);
        require(tap.canTarget(other) && !tap.canTarget(weaver), "Weaver needs an opposing creature");
        tap.getTargets().add(other);
        AbilityUtils.resolve(tap);
        require(other.isTapped() && other.getCounters(CounterEnumType.STUN) == 1, "Weaver tap and stun");
        var vortex = card("Tideborn Vortex").getFirstSpellAbility();
        vortex.setActivatingPlayer(player);
        require(vortex.getMinTargets() == 0 && vortex.getMaxTargets() == 2, "Vortex target count");
        require(vortex.canTarget(other) && vortex.canTarget(weaver), "Vortex creature targets");
        vortex.getTargets().add(other);
        vortex.getTargets().add(weaver);
        AbilityUtils.resolve(vortex);
        require(weaver.isTapped() && weaver.getCounters(CounterEnumType.STUN) == 1 &&
                other.getCounters(CounterEnumType.STUN) == 2, "Vortex must stun both, including tapped creatures");
        System.out.println("CHECK tap and stun");
    }

    static void checkDraftTokens() {
        Card angel = enter(card("Ivory Angel"));
        int hand = player.getCardsIn(ZoneType.Hand).size();
        for (String action : List.of("Trigger0", "Trigger1")) {
            var ability = watched(angel, action).ensureAbility();
            ability.setActivatingPlayer(player);
            AbilityUtils.resolve(ability);
        }
        require(player.getCardsIn(ZoneType.Hand).size() == hand + 1, "Angel draw");
        Card token = player.getCardsIn(ZoneType.Battlefield).stream()
            .filter(c -> c.isToken() && c.getName().equals("Soldier")).findFirst().orElseThrow();
        require(token.isCreature() && token.getType().hasSubtype("Soldier") && token.getColor().hasWhite()
                && token.getNetPower() == 1 && token.getNetToughness() == 1, "Angel Soldier");
        System.out.println("CHECK separate draw and Soldier triggers");
    }

    static void checkDraftScry() {
        Card broker = enter(card("Forecast Broker"));
        Card blocker = opposingCreature("Manifest Clerk");
        Trigger first = watched(broker, "Trigger1");
        require(!first.requirementsCheck(game) && CombatUtil.canBlock(broker, blocker),
                "Unexpected Broker bonus before scry");
        var create = watched(enter(card("Manifest Clerk")), "Trigger0").ensureAbility();
        create.setActivatingPlayer(player);
        int spicesBefore = countSpice();
        AbilityUtils.resolve(create);
        require(countSpice() == spicesBefore + 1, "Clerk Spice");
        require(first.requirementsCheck(game), "Clerk scry did not enable Broker");
        var reward = first.ensureAbility();
        reward.setActivatingPlayer(player);
        AbilityUtils.resolve(reward);
        require(broker.getNetPower() == 3 && !CombatUtil.canBlock(broker, blocker),
                "Broker power and evasion");
        AbilityUtils.resolve(create);
        require(!first.requirementsCheck(game), "Broker enabled twice");
        System.out.println("CHECK Spice, scry and evasion");
    }

    static void checkNexus() {
        for (int i = 0; i < 2; i++) enter(Card.fromPaperCard(
            FModel.getMagicDb().getCommonCards().getCard("Forest"), player));
        // Replacement effects inspect the state immediately before each zone change.
        game.copyLastState();
        Card third = enter(card("Chromatic Nexus"));
        game.copyLastState();
        Card fourth = enter(card("Chromatic Nexus"));
        require(!third.isTapped() && fourth.isTapped(), "Nexus tapped status, third and fourth: " + third.isTapped() + ", " + fourth.isTapped());
        System.out.println("CHECK conditional tapped land");
    }

    static void checkTemporaryExile() {
        Player opponent = game.getPlayers().get(1);
        Card target = opposingCreature("Aegis Warden");
        Card decree = enter(card("Blessed Decree"));
        var exile = watched(decree, "Trigger0").ensureAbility();
        exile.setActivatingPlayer(player);
        require(exile.canTarget(target) && !exile.canTarget(decree), "Decree target restriction");
        exile.getTargets().add(target);
        AbilityUtils.resolve(exile);
        require(opponent.getCardsIn(ZoneType.Exile).contains(target), "Decree did not exile its target");
        game.getAction().moveToGraveyard(decree, null);
        require(opponent.getCardsIn(ZoneType.Battlefield).contains(target), "Decree did not return the exiled creature");
        System.out.println("CHECK temporary exile and return");
    }

    static void checkThopter() {
        Card source = enter(card("Volcanic Astrolabe"));
        var make = source.getSpellAbilities().stream()
            .filter(a -> a.isActivatedAbility() && a.hasParam("TokenScript")).findFirst().orElseThrow();
        make.setActivatingPlayer(player);
        AbilityUtils.resolve(make);
        Card token = player.getCardsIn(ZoneType.Battlefield).stream()
            .filter(c -> c.isToken() && c.getName().equals("Thopter")).findFirst().orElseThrow();
        require(token.isCreature() && token.isArtifact() && token.getType().hasSubtype("Thopter")
                && token.getColor().isColorless() && token.hasKeyword("Flying")
                && token.getNetPower() == 1 && token.getNetToughness() == 1, "Thopter properties");
        System.out.println("CHECK colorless flying Thopter artifact creature");
    }

    static void checkPodRecovery() {
        var library = player.getZone(ZoneType.Library);
        Card creature = card("Pyre Outrider");
        player.getZone(ZoneType.Graveyard).add(creature);
        var sift = card("Sift the Tailings").getFirstSpellAbility();
        sift.setActivatingPlayer(player);
        var recover = sift.getSubAbility();
        require(recover.getMinTargets() == 0 && recover.getMaxTargets() == 1 &&
                recover.canTarget(creature), "Sift must target up to one creature before milling");
        recover.getTargets().add(creature);
        int before = library.size();
        AbilityUtils.resolve(sift);
        require(library.size() == before - 3 && player.getCardsIn(ZoneType.Hand).contains(creature),
                "Sift must return the original target");
        int spices = countSpice();
        require(spices > 0, "Sift Spice");
        Card land = Card.fromPaperCard(FModel.getMagicDb().getCommonCards().getCard("Forest"), player);
        library.add(land, 0);
        var retrieve = watched(enter(card("Drift Retriever")), "Trigger0").ensureAbility();
        retrieve.setActivatingPlayer(player);
        require(!retrieve.getSubAbility().usesTargeting() && retrieve.getSubAbility().hasParam("Optional"),
                "Retriever must allow an optional choice after milling");
        int hand = player.getCardsIn(ZoneType.Hand).size();
        before = library.size();
        AbilityUtils.resolve(retrieve);
        require(library.size() == before - 3 && player.getCardsIn(ZoneType.Hand).size() == hand + 1 &&
                countSpice() == spices + 1, "Retriever mill, land and Spice");
        System.out.println("CHECK targeted and optional graveyard recovery");
    }

    static int countSpice() {
        return (int) player.getCardsIn(ZoneType.Battlefield).stream()
            .filter(c -> c.isToken() && c.getName().equals("Spice")).count();
    }

    static void checkRanger() {
        var library = player.getZone(ZoneType.Library);
        Card land = Card.fromPaperCard(FModel.getMagicDb().getCommonCards().getCard("Forest"), player);
        library.add(land, 0);
        for (int i = 0; i < 3; i++) library.add(card("Pyre Outrider"), 0);
        int before = library.size();
        var choose = watched(enter(card("Floodplain Ranger")), "Trigger0").ensureAbility();
        choose.setActivatingPlayer(player);
        AbilityUtils.resolve(choose);
        require(player.getCardsIn(ZoneType.Battlefield).stream().anyMatch(c -> c.equals(land) && c.isTapped()),
                "Ranger missed the fourth card or failed to tap it");
        require(library.size() == before - 1 && library.get(0).getName().equals("Island"),
                "Ranger failed to put the other three on the bottom");
        System.out.println("CHECK top four and tapped land");
    }

    static void checkPodRemoval() {
        Card small = opposingCreature("Fell Fiend");
        Card large = opposingCreature("Frost Weaver");
        var exile = card("Bless the Sanctuary").getFirstSpellAbility();
        exile.setActivatingPlayer(player);
        require(exile.canTarget(small) && !exile.canTarget(large), "Two-mana exile limit");
        var damage = card("Roaring Surge").getFirstSpellAbility();
        damage.setActivatingPlayer(player);
        Player opponent = game.getPlayers().get(1);
        require(damage.canTarget(large) && !damage.canTarget(opponent), "Surge must exclude players");
        var wrath = card("Roaring Wrath").getFirstSpellAbility();
        wrath.setActivatingPlayer(player);
        require(wrath.canTarget(large) && wrath.canTarget(opponent), "Wrath damage targets");
        int life = opponent.getLife();
        int scry = player.getScryThisTurn();
        wrath.getTargets().add(opponent);
        AbilityUtils.resolve(wrath);
        require(opponent.getLife() == life - 4 && player.getScryThisTurn() == scry + 1, "Wrath damage and scry");
        System.out.println("CHECK exile and damage targets");
    }

    static void checkPodSacrifice() {
        Card runner = enter(card("Slag Runner"));
        Card minder = enter(card("Furnace Minder"));
        Trigger pump = watched(runner, "Trigger0");
        Trigger burn = watched(minder, "Trigger1");
        var event = AbilityKey.newMap();
        event.put(AbilityKey.Card, enter(card("Scoop Drone")));
        Player opponent = game.getPlayers().get(1);
        event.put(AbilityKey.Player, opponent);
        require(!pump.performTest(event) && !burn.performTest(event), "Opponent's sacrifice counted");
        event.put(AbilityKey.Player, player);
        require(pump.performTest(event) && burn.performTest(event), "Missing artifact sacrifice");
        int life = opponent.getLife();
        int power = runner.getNetPower();
        for (Trigger t : List.of(pump, burn)) {
            require(t.limitByActivations(2) == 1, "Missing once-per-turn limit");
            var ability = t.ensureAbility();
            ability.setActivatingPlayer(player);
            AbilityUtils.resolve(ability);
        }
        require(opponent.getLife() == life - 1 && runner.getNetPower() == power + 2,
                "Artifact sacrifice damage and pump");
        System.out.println("CHECK sacrifice controller, limits and rewards");
    }

    static void checkDraft() {
        for (int i = 0; i < 18; i++) player.getZone(ZoneType.Library).add(
            Card.fromPaperCard(FModel.getMagicDb().getCommonCards().getCard("Island"), player));
        if (drafted.contains("Chromatic Nexus")) checkNexus();
        if (drafted.containsAll(List.of("Blessed Decree", "Aegis Warden"))) checkTemporaryExile();
        if (drafted.contains("Volcanic Astrolabe")) checkThopter();
        if (drafted.containsAll(List.of("Slag Runner", "Furnace Minder", "Scoop Drone"))) checkPodSacrifice();
        if (drafted.containsAll(List.of("Floodplain Ranger", "Pyre Outrider"))) checkRanger();
        if (drafted.containsAll(List.of("Sift the Tailings", "Drift Retriever", "Pyre Outrider"))) checkPodRecovery();
        if (drafted.contains("Arcane Invoker")) {
            Card invoker = card("Arcane Invoker");
            require(invoker.hasKeyword("Ward:1"), "Invoker ward cost");
            watched(invoker, "Trigger1");
        }
        if (drafted.contains("Reclamation Clerk")) {
            require(watched(card("Reclamation Clerk"), "Trigger0").limitByActivations(2) == 1,
                    "Reclamation Clerk activation limit");
        }
        if (drafted.containsAll(List.of("Frost Weaver", "Tideborn Vortex"))) checkDraftStun();
        if (drafted.contains("Ivory Angel")) checkDraftTokens();
        if (drafted.containsAll(List.of("Forecast Broker", "Manifest Clerk"))) checkDraftScry();
        if (drafted.containsAll(List.of("Fell Fiend", "Frost Weaver", "Bless the Sanctuary", "Roaring Surge", "Roaring Wrath")))
            checkPodRemoval();
    }


    public static void main(String[] args) {
        try {
            checkDecks(args);
            if (args[2].equals("draft")) {
                checkDraft();
                checkTranslations();
            } else {
                boolean pilot = args[2].equals("pilot");
                checkLands(pilot);
                checkScry();
                checkSpice(args[1], pilot);
                if (pilot) {
                    checkCounter(false);
                    checkCounter(true);
                } else {
                    checkDuals();
                    checkCombat();
                    checkSacrificeAndDeath();
                    checkRecovery();
                    checkSecondSpell();
                }
            }
            System.out.println("PROBE OK");
            System.exit(0);
        } catch (Throwable e) {
            e.printStackTrace();
            System.exit(1);
        }
    }
}
