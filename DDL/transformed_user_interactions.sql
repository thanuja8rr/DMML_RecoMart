CREATE TABLE transformed.user_interactions (
    customer_id character varying(256) ENCODE lzo COLLATE case_sensitive,
    recency bigint ENCODE az64,
    frequency bigint ENCODE az64,
    monetary double precision ENCODE raw,
    avg_order_value double precision ENCODE raw,
    session_count bigint ENCODE az64,
    avg_session_duration double precision ENCODE raw,
    pages_viewed bigint ENCODE az64,
    clicks bigint ENCODE az64,
    campaign_response bigint ENCODE az64,
    wishlist_adds bigint ENCODE az64,
    cart_abandon_rate double precision ENCODE raw,
    returns bigint ENCODE az64,
    segment_label character varying(100) ENCODE lzo COLLATE case_sensitive
)
DISTSTYLE AUTO
SORTKEY ( cart_abandon_rate );