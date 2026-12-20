-- Konta startowe (hasła zahaszowane Werkzeug pbkdf2:sha256):
--   student / student123  (rola: reporter)
--   admin   / admin123    (rola: admin)

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('reporter', 'admin'))
);

CREATE TABLE IF NOT EXISTS issues (
    id SERIAL PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    description TEXT,
    location VARCHAR(150) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'NOWE' CHECK (status IN ('NOWE', 'W TRAKCIE', 'ROZWIAZANE')),
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO users (username, password_hash, role) VALUES
    ('student', 'pbkdf2:sha256:600000$074f64f184dd2526$5bcc136d770e9feacc0904ce4d341d9f12958465a08936cec3761f72c697ba52', 'reporter'),
    ('admin',   'pbkdf2:sha256:600000$a604335499f62068$823c6b84dd671adda92d3fe49afde94a613d5c85f583f1fff8c04dd8e5eadbaf', 'admin')
ON CONFLICT (username) DO NOTHING;

INSERT INTO issues (title, description, location, status, created_by) VALUES
    ('Niedziałający projektor', 'Projektor nie wykrywa sygnału HDMI.', 'Budynek A, sala 104', 'NOWE', (SELECT id FROM users WHERE username = 'student')),
    ('Wyciek wody pod umywalką', 'Kapie z syfonu przy wejściu do łazienki.', 'Budynek B, parter', 'W TRAKCIE', (SELECT id FROM users WHERE username = 'student')),
    ('Przepalona świetlówka', 'Brak oświetlenia przy schodach ewakuacyjnych.', 'Biblioteka, 2. piętro', 'ROZWIAZANE', (SELECT id FROM users WHERE username = 'admin'));
