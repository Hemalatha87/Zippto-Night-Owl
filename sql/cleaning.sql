-- =============================================================================
-- Zippto Night Owl: Reference SQL Cleaning Layer (DuckDB)
-- Note: Production cleaning with SHA-256 raw checksum verification and
-- record-level logging is implemented in src/data_cleaning.py. This SQL file
-- documents the equivalent declarative transformation logic for raw -> clean.
-- =============================================================================

CREATE OR REPLACE VIEW v_raw_orders_standardized AS
WITH parsed AS (
    SELECT
        TRIM(order_id) AS order_id,
        TRIM(customer_id) AS customer_id,
        TRIM(store_id) AS store_id,
        TRIM(rider_id) AS rider_id,
        city AS raw_city,
        CASE LOWER(TRIM(city))
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'blr' THEN 'Bengaluru'
            WHEN 'mumbai' THEN 'Mumbai'
            WHEN 'bombay' THEN 'Mumbai'
            WHEN 'mum' THEN 'Mumbai'
            WHEN 'gurugram' THEN 'Gurugram'
            WHEN 'gurgaon' THEN 'Gurugram'
            WHEN 'ggn' THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd' THEN 'Hyderabad'
            ELSE TRIM(city)
        END AS city,
        TRIM(source_system) AS source_system,
        created_at AS created_at_raw,
        CASE
            WHEN created_at LIKE '%Z'
                THEN CAST(strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata'
            ELSE CAST(strptime(created_at, '%Y-%m-%d %H:%M:%S') AS TIMESTAMP)
        END AS created_at_ist_local,
        UPPER(TRIM(status)) AS status,
        CAST(gmv AS DOUBLE) AS gmv,
        CAST(discount AS DOUBLE) AS discount,
        CAST(delivery_fee AS DOUBLE) AS delivery_fee,
        NULLIF(TRIM(promo_code), '') AS promo_code,
        CAST(promised_minutes AS INTEGER) AS promised_minutes,
        TRY_CAST(NULLIF(TRIM(delivered_minutes), '') AS DOUBLE) AS delivered_minutes,
        LOWER(TRIM(is_test)) = 'true' AS is_test
    FROM read_csv_auto('data/raw/orders.csv', header = true, all_varchar = true)
),
deduped AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY
                CASE WHEN source_system = 'app' THEN 0 ELSE 1 END,
                CASE WHEN raw_city = city THEN 0 ELSE 1 END
        ) AS rn
    FROM parsed
)
SELECT *
FROM deduped
WHERE rn = 1
  AND is_test = FALSE;
