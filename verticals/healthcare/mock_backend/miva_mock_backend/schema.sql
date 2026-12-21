-- MIVA mock appointment backend (stands in for the MediVault API until access is granted).
-- All data is synthetic. Every table is scoped by tenant_id.
-- Double-booking protection has two layers:
--   1. a per-slot advisory lock inside each transaction (no check-then-insert race);
--   2. a partial unique index on active appointments (the database refuses a second booking
--      even if application code is wrong).

CREATE TABLE IF NOT EXISTS tenants (
    id          text PRIMARY KEY,
    name        text NOT NULL,
    api_token   text NOT NULL UNIQUE,
    timezone    text NOT NULL DEFAULT 'Asia/Kolkata'
);

CREATE TABLE IF NOT EXISTS clinics (
    tenant_id   text NOT NULL REFERENCES tenants(id),
    id          text NOT NULL,
    name        text NOT NULL,
    address     text NOT NULL,
    phone       text NOT NULL,
    timings     text NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE IF NOT EXISTS doctors (
    tenant_id     text NOT NULL REFERENCES tenants(id),
    id            text NOT NULL,
    clinic_id     text NOT NULL,
    name          text NOT NULL,
    name_hi       text NOT NULL,
    specialty     text NOT NULL,
    fee_inr       integer NOT NULL CHECK (fee_inr >= 0),
    slot_minutes  integer NOT NULL CHECK (slot_minutes BETWEEN 5 AND 120),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, clinic_id) REFERENCES clinics(tenant_id, id)
);

-- Working blocks per weekday (0 = Monday). Two rows on one day model a break between them.
CREATE TABLE IF NOT EXISTS doctor_schedules (
    tenant_id   text NOT NULL,
    doctor_id   text NOT NULL,
    weekday     smallint NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    start_time  time NOT NULL,
    end_time    time NOT NULL CHECK (end_time > start_time),
    FOREIGN KEY (tenant_id, doctor_id) REFERENCES doctors(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS doctor_leaves (
    tenant_id   text NOT NULL,
    doctor_id   text NOT NULL,
    leave_date  date NOT NULL,
    PRIMARY KEY (tenant_id, doctor_id, leave_date)
);

CREATE TABLE IF NOT EXISTS clinic_holidays (
    tenant_id     text NOT NULL,
    clinic_id     text NOT NULL,
    holiday_date  date NOT NULL,
    name          text NOT NULL,
    PRIMARY KEY (tenant_id, clinic_id, holiday_date)
);

CREATE TABLE IF NOT EXISTS appointments (
    tenant_id     text NOT NULL REFERENCES tenants(id),
    id            text NOT NULL,
    doctor_id     text NOT NULL,
    start_at      timestamptz NOT NULL,
    patient_name  text NOT NULL,
    phone         text NOT NULL CHECK (phone ~ '^[6-9][0-9]{9}$'),
    booked_for    text NOT NULL DEFAULT 'self',
    status        text NOT NULL CHECK (status IN ('booked', 'cancelled')),
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, doctor_id) REFERENCES doctors(tenant_id, id)
);

CREATE UNIQUE INDEX IF NOT EXISTS appointments_one_active_per_slot
    ON appointments (tenant_id, doctor_id, start_at) WHERE status = 'booked';
CREATE INDEX IF NOT EXISTS appointments_by_phone ON appointments (tenant_id, phone);

-- Temporary holds while the caller confirms details. Expired holds are ignored and cleaned up.
CREATE TABLE IF NOT EXISTS slot_holds (
    tenant_id   text NOT NULL,
    id          text NOT NULL,
    doctor_id   text NOT NULL,
    start_at    timestamptz NOT NULL,
    call_id     text NOT NULL,
    expires_at  timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, doctor_id, start_at)
);

-- Stored responses for mutating requests, so a retried request never acts twice.
CREATE TABLE IF NOT EXISTS idempotency_keys (
    tenant_id     text NOT NULL,
    key           text NOT NULL,
    request_hash  text NOT NULL,
    status_code   integer NOT NULL,
    response      jsonb NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, key)
);

CREATE TABLE IF NOT EXISTS waitlist (
    tenant_id     text NOT NULL,
    id            text NOT NULL,
    doctor_id     text NOT NULL,
    wanted_date   date NOT NULL,
    patient_name  text NOT NULL,
    phone         text NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id)
);

-- WhatsApp/SMS confirmations are queued here. The mock never sends anything.
CREATE TABLE IF NOT EXISTS notification_outbox (
    tenant_id       text NOT NULL,
    id              bigserial PRIMARY KEY,
    appointment_id  text NOT NULL,
    kind            text NOT NULL,
    channel         text NOT NULL,
    phone           text NOT NULL,
    payload         jsonb NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_log (
    id          bigserial PRIMARY KEY,
    tenant_id   text NOT NULL,
    action      text NOT NULL,
    entity_id   text NOT NULL,
    detail      jsonb NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
