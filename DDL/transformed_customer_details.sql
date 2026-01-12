CREATE TABLE transformed.customer_details (
    customer_id character varying(256) ENCODE lzo COLLATE case_sensitive,
    gender character varying(50) ENCODE lzo COLLATE case_sensitive,
    age bigint ENCODE az64,
    city character varying(100) ENCODE lzo COLLATE case_sensitive,
    membership_type character varying(100) ENCODE lzo COLLATE case_sensitive,
    total_spend double precision ENCODE raw,
    items_purchased bigint ENCODE az64,
    average_rating double precision ENCODE raw,
    discount_applied boolean ENCODE raw,
    days_since_last_purchase bigint ENCODE az64,
    satisfaction_level character varying(100) ENCODE lzo COLLATE case_sensitive
)
DISTSTYLE AUTO;