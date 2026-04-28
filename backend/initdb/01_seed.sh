#!/bin/bash
set -e

psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<'SQL'
CREATE TABLE ride_bookings (
    booking_date                 DATE,
    booking_time                 TIME,
    booking_id                   TEXT,
    booking_status               TEXT,
    customer_id                  TEXT,
    vehicle_type                 TEXT,
    pickup_location              TEXT,
    drop_location                TEXT,
    avg_vtat                     NUMERIC,
    avg_ctat                     NUMERIC,
    cancelled_by_customer        INTEGER,
    cancellation_reason_customer TEXT,
    cancelled_by_driver          INTEGER,
    cancellation_reason_driver   TEXT,
    incomplete_rides             INTEGER,
    incomplete_rides_reason      TEXT,
    booking_value                INTEGER,
    ride_distance                NUMERIC,
    driver_rating                NUMERIC,
    customer_rating              NUMERIC,
    payment_method               TEXT
);

CREATE INDEX ON ride_bookings (booking_date);
CREATE INDEX ON ride_bookings (booking_status);
CREATE INDEX ON ride_bookings (vehicle_type);
SQL

# The source CSV uses triple-quoted IDs (e.g. """CNR123"""); collapse to single
# quotes so the CSV parser produces plain values like CNR123.
sed 's/"""/"/g' /seed_data/ncr_ride_bookings.csv > /tmp/ride_bookings_cleaned.csv

psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
    -c "\COPY ride_bookings FROM '/tmp/ride_bookings_cleaned.csv' WITH (FORMAT csv, HEADER true, NULL 'null')"

echo "Seeded ride_bookings: $(psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc 'SELECT COUNT(*) FROM ride_bookings') rows"
