"""Collapse public 17Lands Premier Draft games to anonymous card/color counts."""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb


def aggregate(db, games: Path, cards: Path, output: Path, *, exact_colors=False):
    # Older exports lack match_number. Without it, first-game selection is ambiguous.
    if "match_number" not in db.read_parquet(str(games)).columns:
        return False
    db.read_parquet(str(games)).create_view("games", replace=True)
    db.read_parquet(str(cards)).create_view("cards", replace=True)
    if exact_colors and "splash_colors" not in db.table("games").columns:
        return False
    splash = "coalesce(min(splash_colors), '')" if exact_colors else "''"
    lengths = "(2, 3)" if exact_colors else "(2)"
    db.execute(f"""
        CREATE OR REPLACE TEMP TABLE first_games AS
        SELECT draft_id, min(main_colors) AS pair, min(won::int) AS win,
               hash(draft_id) % 2 AS fold, min(num_turns) AS turns, {splash} AS splash
        FROM games
        WHERE match_number=1 AND game_number=1 AND build_index=0
        GROUP BY draft_id HAVING count(*)=1 AND length(min(main_colors)) IN {lengths}
            AND count(won)=1
    """)
    db.execute("""
        CREATE OR REPLACE TEMP TABLE pools AS
        SELECT draft_id,card,max(deck) AS copies,max(opening_hand) AS opening
        FROM cards
        WHERE match_number=1 AND game_number=1 AND build_index=0
            AND (deck>0 OR sideboard>0)
        GROUP BY draft_id,card
    """)
    db.execute("""
        CREATE OR REPLACE TEMP TABLE eligible AS
        SELECT * FROM first_games SEMI JOIN
            (SELECT draft_id FROM pools GROUP BY draft_id HAVING sum(copies)=40)
            USING(draft_id)
    """)
    if exact_colors:
        # Retain splash routes separately, never pool them into three main colors.
        db.sql("""
            SELECT pair,splash,fold,count(*) AS decks
            FROM eligible GROUP BY ALL ORDER BY pair,splash,fold
        """).write_csv(str(output.with_suffix(".routes.csv")), header=True)
        db.execute("DELETE FROM eligible WHERE splash <> ''")
    db.sql("""
        SELECT pair,fold,card,count(*) AS owned,
          sum((copies>0)::int) AS played,
          sum(win) FILTER (copies>0) AS wins,
          sum((opening>0)::int) AS opened,
          sum(win) FILTER (opening>0) AS opening_wins
        FROM eligible JOIN pools USING (draft_id)
        GROUP BY pair,fold,card ORDER BY pair,fold,card
    """).write_csv(str(output), header=True)
    db.sql("""
        SELECT pair,fold,count(*) AS decks, sum(win) AS wins, sum(turns<=7) AS fast
        FROM eligible GROUP BY pair,fold ORDER BY pair,fold
    """).write_csv(str(output.with_suffix(".groups.csv")), header=True)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--exact-colors",
        action="store_true",
        help="Separate unsplashed pairs and triples. Use a separate output directory.",
    )
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    db = duckdb.connect(
        config={"threads": 3, "memory_limit": "2GB", "preserve_insertion_order": False}
    )
    for games in sorted(
        args.inputs.glob("???_games.parquet"), key=lambda p: p.name[:3] != "MKM"
    ):
        code = games.name[:3]
        if aggregate(
            db,
            games,
            args.inputs / f"{code}_game_cards.parquet",
            args.output / f"{code}.csv",
            exact_colors=args.exact_colors,
        ):
            print(code, flush=True)
