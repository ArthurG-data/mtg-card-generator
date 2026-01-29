
first_query_select_top_N_sets = """
WITH selected_set AS ( --select the sets
    SELECT sets.set_id,
           sets.set_name,
           sets.released_at,
           sets.set_type_id
    FROM card_catalog.sets sets
    JOIN card_catalog.set_type_list_ref rt
        ON sets.set_type_id = rt.set_type_id
       AND rt.set_type IN ('masters', 'expansion', 'core')
    WHERE sets.released_at < NOW()
      AND sets.digital = FALSE
    ORDER BY sets.released_at DESC
    LIMIT %s

)
    SELECT ss.set_name,
       ss.released_at,
       c.card_name,
       c.cmc,
       c.mana_cost,
       r.rarity_name,
       ct.type_name AS type,
       ver.oracle_text
FROM selected_set ss
JOIN card_catalog.card_version ver
    ON ss.set_id = ver.set_id
   AND ver.booster = TRUE
JOIN card_catalog.unique_cards_ref c
    ON ver.unique_card_id = c.unique_card_id
JOIN card_catalog.set_type_list_ref rt
    ON ss.set_type_id = rt.set_type_id
JOIN card_catalog.rarities_ref r
    ON ver.rarity_id = r.rarity_id
JOIN card_catalog.card_types ct
    ON c.unique_card_id = ct.unique_card_id
    AND ct.type_category = 'type'
    AND ct.type_name NOT IN ('Token', 'Emblem', 'Scheme', 'Vanguard')
ORDER BY c.card_name;
"""

query_select_last_N_sets_creatures_stats_keywords = """
WITH selected_set AS (
    SELECT sets.set_id,
           sets.set_name,
           sets.released_at,
           sets.set_type_id,
           rt.set_type
    FROM card_catalog.sets sets
    JOIN card_catalog.set_type_list_ref rt
        ON sets.set_type_id = rt.set_type_id
       AND rt.set_type IN ('masters', 'expansion', 'core')
    WHERE sets.released_at < NOW()
      AND sets.digital = FALSE
    ORDER BY sets.released_at DESC
    LIMIT %s
)
SELECT ss.set_name,
       ss.released_at,
       ss.set_type,
       c.card_name,
       c.cmc,
       c.mana_cost,
       r.rarity_name,
       ct.type_name AS type,
       ver.oracle_text,
       COALESCE(string_agg(DISTINCT kw.keyword_name, ' | '), '') AS keywords,
       MAX(cvs.stat_value) FILTER (WHERE csr.stat_name = 'power')      AS power,
       MAX(cvs.stat_value) FILTER (WHERE csr.stat_name = 'toughness')  AS toughness,
       MAX(cvs.stat_value) FILTER (WHERE csr.stat_name = 'loyalty')    AS loyalty,
       MAX(cvs.stat_value) FILTER (WHERE csr.stat_name = 'defense')    AS defense
FROM selected_set ss
JOIN card_catalog.card_version ver
    ON ss.set_id = ver.set_id
   AND ver.booster = TRUE
JOIN card_catalog.unique_cards_ref c
    ON ver.unique_card_id = c.unique_card_id
JOIN card_catalog.set_type_list_ref rt
    ON ss.set_type_id = rt.set_type_id
JOIN card_catalog.rarities_ref r
    ON ver.rarity_id = r.rarity_id
JOIN card_catalog.card_types ct
    ON c.unique_card_id = ct.unique_card_id
    AND ct.type_category = 'type'
    AND ct.type_name NOT IN ('Token', 'Emblem', 'Scheme', 'Vanguard')
LEFT JOIN card_catalog.card_keyword ck
    ON c.unique_card_id = ck.unique_card_id
LEFT JOIN card_catalog.keywords_ref kw
    ON ck.keyword_id = kw.keyword_id
LEFT JOIN card_catalog.card_version_stats cvs
    ON ver.card_version_id = cvs.card_version_id
LEFT JOIN card_catalog.card_stats_ref csr
    ON cvs.stat_id = csr.stat_id
WHERE rt.set_type IN ('masters', 'expansion', 'core')
  AND c.card_name IS NOT NULL
  AND ct.type_name = 'Creature'
GROUP BY ss.set_name,
         ss.released_at,
         c.card_name,
         c.cmc,
         c.mana_cost,
         r.rarity_name,
         ct.type_name,
         ss.set_type,
         ver.oracle_text
ORDER BY c.card_name;
"""

query_select_keywords_list_cleaned = """
SELECT keyword_name
FROM card_catalog.keywords_ref
WHERE keyword_name not in ('Treasure', 'Mill');
"""