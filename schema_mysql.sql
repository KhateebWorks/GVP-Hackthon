-- ============================================================================
-- SevaSetu AI - Production MySQL 8.0+ Database Schema
-- Problem Statement: PS-INFRA-03
-- Note: Sensitive fields (account numbers, ID numbers) are stored Fernet-encrypted.
-- Never store passwords in plain text, ATM PINs, UPI PINs, CVVs, or OTPs.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS sevasetu_ai
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE sevasetu_ai;

CREATE TABLE IF NOT EXISTS departments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    description TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(160) NOT NULL,
    email VARCHAR(180) NOT NULL UNIQUE,
    phone VARCHAR(20) NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('applicant', 'officer', 'admin') NOT NULL DEFAULT 'applicant',
    preferred_language VARCHAR(5) NOT NULL DEFAULT 'en',
    department_id INT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_users_department FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS services (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(60) NOT NULL UNIQUE,
    name_en VARCHAR(160) NOT NULL,
    name_hi VARCHAR(160) NOT NULL,
    name_te VARCHAR(160) NOT NULL,
    description_en TEXT NOT NULL,
    description_hi TEXT NULL,
    description_te TEXT NULL,
    department_id INT NULL,
    requires_banking BOOLEAN NOT NULL DEFAULT FALSE,
    has_application_fee BOOLEAN NOT NULL DEFAULT FALSE,
    fee_amount_inr DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_demo_config BOOLEAN NOT NULL DEFAULT TRUE,
    fields_schema_json LONGTEXT NOT NULL,
    required_docs_json LONGTEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_services_department FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS validation_rules (
    id INT AUTO_INCREMENT PRIMARY KEY,
    service_id INT NULL,
    rule_code VARCHAR(80) NOT NULL UNIQUE,
    category VARCHAR(40) NOT NULL,
    field_name VARCHAR(80) NOT NULL,
    rule_type VARCHAR(40) NOT NULL,
    params_json TEXT NOT NULL,
    severity ENUM('info', 'warning', 'error', 'critical') NOT NULL DEFAULT 'error',
    message_en TEXT NOT NULL,
    message_hi TEXT NULL,
    message_te TEXT NULL,
    suggestion_en TEXT NULL,
    suggestion_hi TEXT NULL,
    suggestion_te TEXT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_demo_rule BOOLEAN NOT NULL DEFAULT TRUE,
    created_by INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_rules_service FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE,
    CONSTRAINT fk_rules_creator FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS bank_ifsc_reference (
    id INT AUTO_INCREMENT PRIMARY KEY,
    ifsc_code VARCHAR(11) NOT NULL UNIQUE,
    bank_name VARCHAR(160) NOT NULL,
    branch_name VARCHAR(160) NOT NULL,
    city VARCHAR(100) NULL,
    state VARCHAR(100) NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS applications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reference_no VARCHAR(40) NOT NULL UNIQUE,
    applicant_id INT NOT NULL,
    service_id INT NOT NULL,
    assigned_officer_id INT NULL,
    status ENUM(
        'draft',
        'needs_correction',
        'validated_ready',
        'submitted',
        'under_review',
        'info_requested',
        'approved',
        'rejected'
    ) NOT NULL DEFAULT 'draft',
    form_data_json LONGTEXT NOT NULL,
    language_used VARCHAR(5) NOT NULL DEFAULT 'en',
    readiness_score DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
    readiness_breakdown_json TEXT NULL,
    validation_acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
    acknowledged_at DATETIME NULL,
    is_synthetic_demo BOOLEAN NOT NULL DEFAULT FALSE,
    duplicate_flag BOOLEAN NOT NULL DEFAULT FALSE,
    duplicate_matches_json TEXT NULL,
    initial_issue_count INT NULL,
    latest_issue_count INT NOT NULL DEFAULT 0,
    officer_remarks TEXT NULL,
    submitted_at DATETIME NULL,
    decided_at DATETIME NULL,
    retention_expires_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_apps_applicant FOREIGN KEY (applicant_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_apps_service FOREIGN KEY (service_id) REFERENCES services(id),
    CONSTRAINT fk_apps_officer FOREIGN KEY (assigned_officer_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_apps_status (status),
    INDEX idx_apps_applicant (applicant_id),
    INDEX idx_apps_officer (assigned_officer_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS application_documents (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    doc_type VARCHAR(60) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename VARCHAR(255) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    file_size_bytes INT NOT NULL,
    sha256_hash VARCHAR(64) NOT NULL,
    is_valid_format BOOLEAN NOT NULL DEFAULT TRUE,
    is_readable BOOLEAN NOT NULL DEFAULT TRUE,
    readability_score DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
    ocr_engine VARCHAR(60) NULL,
    ocr_status VARCHAR(40) NOT NULL DEFAULT 'pending',
    detected_doc_class VARCHAR(60) NULL,
    extracted_text LONGTEXT NULL,
    extracted_fields_json LONGTEXT NULL,
    confirmed_fields_json LONGTEXT NULL,
    applicant_confirmed_ocr BOOLEAN NOT NULL DEFAULT FALSE,
    expiry_date DATE NULL,
    is_expired BOOLEAN NOT NULL DEFAULT FALSE,
    is_duplicate BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_docs_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
    INDEX idx_docs_sha256 (sha256_hash)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS validation_runs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    run_number INT NOT NULL DEFAULT 1,
    triggered_by INT NULL,
    readiness_score DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
    breakdown_json TEXT NULL,
    total_issues INT NOT NULL DEFAULT 0,
    critical_count INT NOT NULL DEFAULT 0,
    error_count INT NOT NULL DEFAULT 0,
    warning_count INT NOT NULL DEFAULT 0,
    info_count INT NOT NULL DEFAULT 0,
    resolved_since_initial INT NOT NULL DEFAULT 0,
    summary_json TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_runs_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
    CONSTRAINT fk_runs_user FOREIGN KEY (triggered_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS validation_issues (
    id INT AUTO_INCREMENT PRIMARY KEY,
    run_id INT NOT NULL,
    application_id INT NOT NULL,
    issue_key VARCHAR(120) NOT NULL,
    field_name VARCHAR(80) NOT NULL,
    entered_value TEXT NULL,
    extracted_value TEXT NULL,
    category VARCHAR(40) NOT NULL,
    severity ENUM('info', 'warning', 'error', 'critical') NOT NULL,
    detection_method VARCHAR(40) NOT NULL,
    rule_code VARCHAR(80) NOT NULL,
    certainty_label VARCHAR(40) NOT NULL,
    confidence DECIMAL(4, 2) NULL,
    explanation_en TEXT NOT NULL,
    explanation_hi TEXT NULL,
    explanation_te TEXT NULL,
    suggestion_en TEXT NULL,
    suggestion_hi TEXT NULL,
    suggestion_te TEXT NULL,
    resolution_status ENUM('open', 'accepted', 'rejected', 'edited', 'resolved') NOT NULL DEFAULT 'open',
    applicant_confirmed_value TEXT NULL,
    resolved_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_issues_run FOREIGN KEY (run_id) REFERENCES validation_runs(id) ON DELETE CASCADE,
    CONSTRAINT fk_issues_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS correction_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    issue_id INT NULL,
    user_id INT NOT NULL,
    field_name VARCHAR(80) NOT NULL,
    original_value TEXT NULL,
    suggested_value TEXT NULL,
    confirmed_value TEXT NULL,
    action ENUM('accepted', 'rejected', 'edited', 'ocr_confirmed', 'smart_fill') NOT NULL,
    explicit_confirmation BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_corr_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
    CONSTRAINT fk_corr_issue FOREIGN KEY (issue_id) REFERENCES validation_issues(id) ON DELETE SET NULL,
    CONSTRAINT fk_corr_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS banking_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL UNIQUE,
    account_holder_name VARCHAR(160) NULL,
    bank_name VARCHAR(160) NULL,
    branch_name VARCHAR(160) NULL,
    account_number_encrypted TEXT NULL,
    account_number_masked VARCHAR(40) NULL,
    account_number_last4 VARCHAR(4) NULL,
    confirm_matched BOOLEAN NOT NULL DEFAULT FALSE,
    ifsc_code VARCHAR(11) NULL,
    account_type VARCHAR(30) NULL,
    consent_given BOOLEAN NOT NULL DEFAULT FALSE,
    consent_timestamp DATETIME NULL,
    basic_format_status VARCHAR(40) NOT NULL DEFAULT 'pending',
    name_match_score DECIMAL(4, 2) NULL,
    name_match_status VARCHAR(40) NOT NULL DEFAULT 'pending',
    verification_status ENUM(
        'Format Validated',
        'Information Matched',
        'Verification Pending',
        'Verified by Authorised Provider',
        'Verification Failed',
        'Manual Review Required',
        'Not Started'
    ) NOT NULL DEFAULT 'Not Started',
    is_simulated_mode BOOLEAN NOT NULL DEFAULT TRUE,
    provider_name VARCHAR(80) NULL,
    verification_reference_id VARCHAR(100) NULL,
    provider_response_json TEXT NULL,
    verified_at DATETIME NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_bank_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS bank_verification_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    banking_record_id INT NOT NULL,
    requested_by INT NOT NULL,
    mode VARCHAR(30) NOT NULL,
    reference_id VARCHAR(100) NOT NULL,
    status VARCHAR(50) NOT NULL,
    name_match_score DECIMAL(4, 2) NULL,
    error_message TEXT NULL,
    response_json TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_bvl_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
    CONSTRAINT fk_bvl_rec FOREIGN KEY (banking_record_id) REFERENCES banking_records(id) ON DELETE CASCADE,
    CONSTRAINT fk_bvl_user FOREIGN KEY (requested_by) REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payment_transactions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    user_id INT NOT NULL,
    service_id INT NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL UNIQUE,
    gateway VARCHAR(40) NOT NULL DEFAULT 'razorpay_test',
    is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
    razorpay_order_id VARCHAR(100) NULL UNIQUE,
    razorpay_payment_id VARCHAR(100) NULL UNIQUE,
    amount_inr DECIMAL(10, 2) NOT NULL,
    currency VARCHAR(10) NOT NULL DEFAULT 'INR',
    status ENUM('created', 'pending', 'paid', 'failed', 'cancelled', 'refund_requested', 'refunded') NOT NULL DEFAULT 'created',
    receipt_no VARCHAR(60) NOT NULL UNIQUE,
    signature_verified BOOLEAN NOT NULL DEFAULT FALSE,
    webhook_verified BOOLEAN NOT NULL DEFAULT FALSE,
    failure_reason TEXT NULL,
    metadata_json TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_pay_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
    CONSTRAINT fk_pay_user FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_pay_service FOREIGN KEY (service_id) REFERENCES services(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS consent_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    application_id INT NULL,
    consent_type VARCHAR(60) NOT NULL,
    consent_text TEXT NOT NULL,
    granted BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    revoked_at DATETIME NULL,
    CONSTRAINT fk_cons_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_cons_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    application_id INT NULL,
    level VARCHAR(20) NOT NULL DEFAULT 'info',
    title_en VARCHAR(180) NOT NULL,
    title_hi VARCHAR(180) NULL,
    title_te VARCHAR(180) NULL,
    message_en TEXT NOT NULL,
    message_hi TEXT NULL,
    message_te TEXT NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_notif_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_notif_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    user_id INT NULL,
    user_role VARCHAR(30) NULL,
    application_id INT NULL,
    application_ref VARCHAR(40) NULL,
    action VARCHAR(80) NOT NULL,
    entity_type VARCHAR(60) NULL,
    entity_id VARCHAR(60) NULL,
    original_value_redacted TEXT NULL,
    new_value_redacted TEXT NULL,
    details_json LONGTEXT NULL,
    ip_address VARCHAR(64) NULL,
    INDEX idx_audit_app (application_id),
    INDEX idx_audit_action (action),
    INDEX idx_audit_time (timestamp)
) ENGINE=InnoDB;
