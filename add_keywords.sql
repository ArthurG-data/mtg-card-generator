CREATE OR REPLACE FUNCTION card_catalog.add_keywords(
        p_set_name TEXT,
        p_collector_number TEXT,
        p_keywords TEXT
)
 RETURNS VOID AS $$
 DECLARE
    v_card_id UUID;
    v_keywords TEXT[];
    v_keyword TEXT;
    v_keyword_id INT;
    v_current_date DATE;
    v_release_at DATE;
BEGIN
    v_keywords := string_to_array(p_keywords, ' | ');

    SELECT ucr.unique_card_id, sr.released_at
    FROM card_catalog.unique_cards_ref ucr 
    JOIN card_catalog.card_version cv ON cv.unique_card_id = ucr.unique_card_id
    JOIN card_catalog.sets sr ON cv.set_id = sr.set_id
    WHERE sr.set_name = p_set_name
      AND cv.collector_number = p_collector_number
    INTO v_card_id, v_release_at;
    IF v_card_id IS NULL THEN
        RAISE EXCEPTION 'Card version not found for %, %', p_set_name, p_collector_number;
    END IF;
    IF p_keywords IS NULL OR btrim(p_keywords) = '' THEN
        RETURN;
    END IF;

    DELETE FROM card_catalog.card_keyword
    WHERE unique_card_id = v_card_id;

    FOR v_keyword IN SELECT btrim(kw_name) FROM unnest(v_keywords) AS kw_name
    LOOP
        IF v_keyword IS NULL OR v_keyword = '' THEN
            CONTINUE;
        END IF;

        SELECT keyword_id, first_added
        FROM card_catalog.keywords_ref
        WHERE keyword_name = v_keyword
        INTO v_keyword_id, v_current_date;

        IF v_keyword_id IS NULL THEN
            INSERT INTO card_catalog.keywords_ref (keyword_name, first_added)
            VALUES (v_keyword, v_release_at)
            RETURNING keyword_id INTO v_keyword_id;
        END IF;

        IF v_current_date IS NULL OR v_release_at < v_current_date THEN
            UPDATE card_catalog.keywords_ref
            SET first_added = v_release_at
            WHERE keyword_id = v_keyword_id;
        END IF;

        INSERT INTO card_catalog.card_keyword (unique_card_id, keyword_id)
        VALUES (v_card_id, v_keyword_id)
        ON CONFLICT DO NOTHING;
    END LOOP;
 END;
 $$ LANGUAGE plpgsql;