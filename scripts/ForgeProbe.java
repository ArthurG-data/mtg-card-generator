// Run in source-file mode against the unmodified desktop JAR. No engine classes are vendored.
import forge.GuiDesktop;
import forge.gui.GuiBase;
import forge.model.FModel;
import forge.deck.io.DeckSerializer;
import forge.game.*;
import forge.game.ability.AbilityKey;
import forge.game.ability.AbilityUtils;
import forge.game.card.Card;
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
        List<RegisteredPlayer> seats = new ArrayList<>();
        for (String deckName : List.of("Basin", "Caravan")) {
            var deck = DeckSerializer.fromFile(new File(System.getProperty("user.home"),
                ".forge/decks/constructed/" + deckName + ".dck"));
            require(deck != null && deck.getMain().countAll() == 40, "Deck size " + deckName);
            for (var entry : deck.getMain()) {
                var pc = entry.getKey();
                String name = pc.getName();
                String number = "-";
                if (!List.of("Island","Plains","Forest").contains(name)) {
                    require(pc.getRules().isCustom() && pc.getEdition().equals(edition), "Unexpected edition " + name);
                    number = pc.getCollectorNumber();
                }
                System.out.println("LOADED\t" + deckName + "\t" + name + "\t" + number + "\t" + entry.getValue());
            }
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

    static void checkLands() {
        Card planner = enter(card("Dew Basin Planner"));
        Trigger second = watched(planner, "Landfall");
        watched(card("Sand Plume Skater"), "Landfall");
        watched(card("Basin Prowler"), "Landfall");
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

    static void checkSpice(String tokenId) {
        Card lookout = enter(card("Cistern Lookout"));
        Card hauler = enter(card("Cartridge Hauler"));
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

        require(lookout.hasKeyword("Flying") && lookout.getNetPower()==2 && hauler.getNetPower()==3, "Missing Spice bonus");
        player.getZone(ZoneType.Battlefield).remove(spice);
        game.getAction().checkStaticAbilities();
        require(!lookout.hasKeyword("Flying") && lookout.getNetPower()==1 && hauler.getNetPower()==2, "Stale Spice bonus");
        int count = player.getScryThisTurn();
        use.setActivatingPlayer(player);
        AbilityUtils.resolve(use);
        require(player.getScryThisTurn() == count+1, "Spice did not scry");

    }

    public static void main(String[] args) {
        try {
            checkDecks(args);
            checkLands();
            checkScry();
            checkSpice(args[1]);
            checkCounter(false);
            checkCounter(true);
            System.out.println("PROBE OK");
            System.exit(0);
        } catch (Throwable e) {
            e.printStackTrace();
            System.exit(1);
        }
    }
}
