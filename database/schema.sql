CREATE TABLE IF NOT EXISTS dataset_sources (
    source_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    source_url TEXT,
    license_note TEXT,
    project_use TEXT,
    dataset_version TEXT,
    retrieved_at TEXT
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
    review_status TEXT,
    active INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS medication_import_staging (
    staging_id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_name TEXT,
    generic_name TEXT,
    ingredient_name TEXT,
    rxcui TEXT,
    source_name TEXT,
    source_record_id TEXT,
    dataset_version TEXT,
    mapping_status TEXT NOT NULL,
    validation_message TEXT,
    candidate_ingredients TEXT
);

CREATE TABLE IF NOT EXISTS interaction_import_staging (
    staging_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ingredient_a_name TEXT,
    ingredient_b_name TEXT,
    ingredient_a_id INTEGER,
    ingredient_b_id INTEGER,
    relation TEXT,
    description TEXT,
    severity_if_sourced TEXT,
    source_name TEXT,
    source_url TEXT,
    source_record_id TEXT,
    version TEXT,
    validation_status TEXT NOT NULL,
    validation_message TEXT,
    review_status TEXT NOT NULL,
    activated_rule_id INTEGER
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
    review_date TEXT,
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

CREATE INDEX IF NOT EXISTS idx_patients_user_id ON patients(user_id);
CREATE INDEX IF NOT EXISTS idx_medications_product_name ON medications(product_name);
CREATE INDEX IF NOT EXISTS idx_medications_ingredient_id ON medications(ingredient_id);
CREATE INDEX IF NOT EXISTS idx_patient_medications_patient_status
    ON patient_medications(patient_id, status);
CREATE INDEX IF NOT EXISTS idx_interaction_rules_pair_active
    ON interaction_rules(ingredient_a_id, ingredient_b_id, active);
CREATE INDEX IF NOT EXISTS idx_dosage_rules_ingredient_active
    ON dosage_rules(ingredient_id, active);
CREATE INDEX IF NOT EXISTS idx_analysis_history_patient_time
    ON analysis_history(patient_id, analyzed_at);
CREATE INDEX IF NOT EXISTS idx_safety_alerts_analysis_category
    ON safety_alerts(analysis_id, category);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs(created_at);
