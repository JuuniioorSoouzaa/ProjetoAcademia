CREATE TABLE units (
    id text PRIMARY KEY,
    name text NOT NULL UNIQUE CHECK (btrim(name) <> '')
);

INSERT INTO units (id, name)
VALUES ('florianopolis', 'Un- Florianópolis'), ('sao-jose', 'Un-SaoJose');

ALTER TABLE enrollments ADD COLUMN unit_id text REFERENCES units (id);

CREATE INDEX enrollments_unit_idx ON enrollments (unit_id);

-- Matrículas anteriores podem continuar sem unidade até que ela seja informada.
CREATE FUNCTION require_enrollment_unit() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.unit_id IS NULL THEN
        RAISE not_null_violation USING COLUMN = 'unit_id', MESSAGE = 'Informe a unidade da matrícula.';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER enrollments_require_unit
    BEFORE INSERT OR UPDATE OF unit_id ON enrollments
    FOR EACH ROW EXECUTE FUNCTION require_enrollment_unit();
