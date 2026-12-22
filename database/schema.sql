CREATE TABLE IF NOT EXISTS dataset_sources (
    source_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    source_url TEXT,
    license_note TEXT,
    project_use TEXT
);

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS patients (
    patient_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE,
    full_name TEXT NOT NULL,
    date_of_birth TEXT,
    age INTEGER,
    sex TEXT,
    optional_profile_fields TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS ingredients (
    ingredient_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    rxcui TEXT UNIQUE
);

CREATE TABLE IF NOT EXISTS medications (
    medication_id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_name TEXT NOT NULL,
    generic_name TEXT,
    ingredient_id INTEGER,
    rxcui TEXT,
    strength TEXT,
    dosage_form TEXT,
    route TEXT,

    FOREIGN KEY (ingredient_id) REFERENCES ingredients(ingredient_id)
);

CREATE TABLE IF NOT EXISTS patient_medications (
    patient_medication_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    medication_id INTEGER NOT NULL,
    dose_value REAL,
    dose_unit TEXT,
    frequency TEXT,
    start_date TEXT,
    end_date TEXT,
    prescriber TEXT,
    status TEXT DEFAULT 'Active',

    FOREIGN KEY (patient_id) REFERENCES patients(patient_id),
    FOREIGN KEY (medication_id) REFERENCES medications(medication_id)
);

CREATE TABLE IF NOT EXISTS interaction_rules (
    rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ingredient_a_id INTEGER NOT NULL,
    ingredient_b_id INTEGER NOT NULL,
    relation TEXT NOT NULL,
    description TEXT,
    severity_if_sourced TEXT,
    source_name TEXT,
    source_url TEXT,
    source_record_id TEXT,
    version TEXT,
    review_status TEXT
);

CREATE TABLE IF NOT EXISTS dosage_rules (
    dosage_rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ingredient_id INTEGER NOT NULL,
    formulation TEXT,
    route TEXT,
    population_scope TEXT,
    min_value REAL,
    max_value REAL,
    unit TEXT,
    source_url TEXT,
    reviewed_by TEXT,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS analysis_history (
    analysis_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    analyzed_at TEXT DEFAULT CURRENT_TIMESTAMP,
    active_medication_count INTEGER DEFAULT 0,
    alert_count INTEGER DEFAULT 0,
    dataset_version TEXT,

    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
);

CREATE TABLE IF NOT EXISTS safety_alerts (
    alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id INTEGER NOT NULL,
    category TEXT NOT NULL,
    severity TEXT,
    rule_id TEXT,
    message TEXT NOT NULL,
    source_url TEXT,
    review_status TEXT,
    review_note TEXT,

    FOREIGN KEY (analysis_id) REFERENCES analysis_history(analysis_id)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    action TEXT NOT NULL,
    entity_type TEXT,
    entity_id INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id) REFERENCES users(user_id)
);
