INSERT INTO plans (id, name, duration_days, price_cents)
VALUES
    ('mensal', 'Mensal', 30, 11990),
    ('trimestral', 'Trimestral', 90, 29990);

INSERT INTO coupons (code, discount_percent, first_enrollment_only)
VALUES ('HIGH10', 10, true);

INSERT INTO coupon_plans (coupon_code, plan_id)
VALUES ('HIGH10', 'mensal'), ('HIGH10', 'trimestral');
