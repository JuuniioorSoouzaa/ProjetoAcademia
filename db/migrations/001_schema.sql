CREATE TABLE students (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name varchar(100) NOT NULL CHECK (btrim(full_name) <> ''),
    email varchar(120) NOT NULL CHECK (email <> '' AND email = btrim(email)),
    phone varchar(24) NOT NULL CHECK (btrim(phone) <> ''),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX students_email_unique ON students (lower(email));

CREATE TABLE plans (
    id text PRIMARY KEY,
    name text NOT NULL,
    duration_days integer NOT NULL CHECK (duration_days > 0),
    price_cents integer NOT NULL CHECK (price_cents > 0),
    is_active boolean NOT NULL DEFAULT true
);

CREATE TABLE coupons (
    code varchar(32) PRIMARY KEY CHECK (code ~ '^[A-Z0-9_-]+$'),
    discount_percent integer NOT NULL CHECK (discount_percent BETWEEN 1 AND 100),
    first_enrollment_only boolean NOT NULL DEFAULT true,
    is_active boolean NOT NULL DEFAULT true,
    starts_at timestamptz,
    ends_at timestamptz,
    CHECK (ends_at > starts_at)
);

CREATE TABLE coupon_plans (
    coupon_code varchar(32) NOT NULL REFERENCES coupons (code),
    plan_id text NOT NULL REFERENCES plans (id),
    PRIMARY KEY (coupon_code, plan_id)
);

CREATE TABLE enrollments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id bigint NOT NULL REFERENCES students (id),
    plan_id text NOT NULL REFERENCES plans (id),
    coupon_code varchar(32),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'cancelled')),
    duration_days integer NOT NULL CHECK (duration_days > 0),
    price_cents integer NOT NULL CHECK (price_cents > 0),
    discount_cents integer NOT NULL DEFAULT 0 CHECK (discount_cents BETWEEN 0 AND price_cents),
    total_cents integer GENERATED ALWAYS AS (price_cents - discount_cents) STORED,
    starts_at timestamptz,
    ends_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (coupon_code, plan_id) REFERENCES coupon_plans (coupon_code, plan_id),
    UNIQUE (id, total_cents),
    CHECK (coupon_code IS NOT NULL OR discount_cents = 0),
    CHECK ((starts_at IS NULL) = (ends_at IS NULL)),
    CHECK (ends_at > starts_at),
    CHECK (status <> 'active' OR starts_at IS NOT NULL),
    CHECK (status <> 'pending' OR starts_at IS NULL)
);

CREATE INDEX enrollments_student_idx ON enrollments (student_id);

CREATE TABLE payments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    enrollment_id bigint NOT NULL,
    amount_cents integer NOT NULL CHECK (amount_cents > 0),
    method text NOT NULL CHECK (method IN ('pix', 'card')),
    provider text NOT NULL CHECK (btrim(provider) <> ''),
    provider_reference text CHECK (btrim(provider_reference) <> ''),
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'declined', 'cancelled', 'refunded')),
    approved_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (enrollment_id, amount_cents) REFERENCES enrollments (id, total_cents),
    UNIQUE (provider, provider_reference),
    CHECK ((status IN ('approved', 'refunded')) = (approved_at IS NOT NULL)),
    CHECK (approved_at IS NULL OR provider_reference IS NOT NULL)
);

CREATE INDEX payments_enrollment_idx ON payments (enrollment_id);
CREATE UNIQUE INDEX payments_one_approved_per_enrollment
    ON payments (enrollment_id) WHERE status = 'approved';
