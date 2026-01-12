CREATE TABLE transformed.customer_transactions (
    customer_id character varying(256) ENCODE lzo COLLATE case_sensitive,
    customer_name character varying(256) ENCODE lzo COLLATE case_sensitive,
    purchase_date timestamp without time zone ENCODE az64,
    product_category character varying(256) ENCODE lzo COLLATE case_sensitive,
    product_price double precision ENCODE raw,
    quantity bigint ENCODE az64,
    total_purchase_amount double precision ENCODE raw,
    payment_method character varying(100) ENCODE lzo COLLATE case_sensitive,
    returns bigint ENCODE az64,
    age bigint ENCODE az64,
    gender character varying(50) ENCODE lzo COLLATE case_sensitive,
    churn bigint ENCODE az64,
    city character varying(256) ENCODE lzo COLLATE case_sensitive,
    source_file character varying(512) ENCODE lzo COLLATE case_sensitive,
    ingest_time character varying(64) ENCODE lzo COLLATE case_sensitive
)
DISTSTYLE AUTO
SORTKEY ( purchase_date );