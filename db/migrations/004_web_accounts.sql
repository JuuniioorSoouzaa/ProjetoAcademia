CREATE TABLE web_accounts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email varchar(120) NOT NULL UNIQUE CHECK (email <> '' AND email = lower(btrim(email))),
    display_name varchar(100) NOT NULL CHECK (btrim(display_name) <> ''),
    password_hash text NOT NULL,
    role text NOT NULL CHECK (role IN ('aluno', 'equipe')),
    student_id bigint UNIQUE REFERENCES students (id),
    unit_id text REFERENCES units (id),
    is_active boolean NOT NULL DEFAULT true,
    CHECK (
        (role = 'aluno' AND student_id IS NOT NULL AND unit_id IS NULL) OR
        (role = 'equipe' AND student_id IS NULL AND unit_id IS NOT NULL)
    )
);
