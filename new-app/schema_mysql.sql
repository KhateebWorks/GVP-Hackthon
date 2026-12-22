-- SevaSetu AI - Relational MySQL 8.0+ Schema
-- Complete schema covering all 20+ tables specified for the platform.

CREATE DATABASE IF NOT EXISTS sevasetu_ai
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE sevasetu_ai;

CREATE TABLE roles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    description VARCHAR(255) DEFAULT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role_id INT NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(190) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    preferred_language VARCHAR(5) NOT NULL DEFAULT 'en',
    phone VARCHAR(20) DEFAULT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_users_role (role_id),
    CONSTRAINT fk_users_role FOREIGN KEY (role_id) REFERENCES roles(id)
) ENGINE=InnoDB;

CREATE TABLE service_categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    slug VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    description TEXT,
    icon VARCHAR(60) DEFAULT 'file-text',
    display_order INT NOT NULL DEFAULT 0,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE services (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category_id INT NOT NULL,
    slug VARCHAR(100) NOT NULL UNIQUE,
    name VARCHAR(180) NOT NULL,
    short_description VARCHAR(300) NOT NULL,
    description TEXT,
    eligibility_summary TEXT,
    supported_formats VARCHAR(100) NOT NULL DEFAULT 'pdf,jpg,jpeg,png',
    max_file_size_mb INT NOT NULL DEFAULT 5,
    current_version INT NOT NULL DEFAULT 1,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_services_category (category_id),
    CONSTRAINT fk_services_category FOREIGN KEY (category_id) REFERENCES service_categories(id)
) ENGINE=InnoDB;

CREATE TABLE service_versions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    service_id INT NOT NULL,
    version_number INT NOT NULL,
    change_summary VARCHAR(500) NOT NULL,
    effective_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_by INT DEFAULT NULL,
    is_published TINYINT(1) NOT NULL DEFAULT 1,
    config_snapshot JSON DEFAULT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_service_version (service_id, version_number),
    CONSTRAINT fk_sv_service FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE,
    CONSTRAINT fk_sv_admin FOREIGN KEY (published_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE service_fields (
    id INT AUTO_INCREMENT PRIMARY KEY,
    service_id INT NOT NULL,
    field_key VARCHAR(100) NOT NULL,
    canonical_key VARCHAR(100) DEFAULT NULL,
    label VARCHAR(180) NOT NULL,
    field_type VARCHAR(40) NOT NULL DEFAULT 'text',
    section VARCHAR(80) NOT NULL DEFAULT 'Personal Details',
    placeholder VARCHAR(200) DEFAULT NULL,
    help_text VARCHAR(400) DEFAULT NULL,
    options_json JSON DEFAULT NULL,
    is_required TINYINT(1) NOT NULL DEFAULT 1,
    is_sensitive TINYINT(1) NOT NULL DEFAULT 0,
    display_order INT NOT NULL DEFAULT 0,
    UNIQUE KEY uq_service_field (service_id, field_key),
    INDEX idx_sf_canonical (canonical_key),
    CONSTRAINT fk_sf_service FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE validation_rules (
    id INT AUTO_INCREMENT PRIMARY KEY,
    service_id INT NOT NULL,
    field_key VARCHAR(100) NOT NULL,
    rule_type VARCHAR(60) NOT NULL,
    rule_params_json JSON DEFAULT NULL,
    severity VARCHAR(20) NOT NULL DEFAULT 'high',
    error_message VARCHAR(400) NOT NULL,
    explanation TEXT,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    INDEX idx_vr_service (service_id),
    CONSTRAINT fk_vr_service FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE document_requirements (
    id INT AUTO_INCREMENT PRIMARY KEY,
    service_id INT NOT NULL,
    doc_type VARCHAR(80) NOT NULL,
    display_name VARCHAR(180) NOT NULL,
    description VARCHAR(400) DEFAULT NULL,
    is_mandatory TINYINT(1) NOT NULL DEFAULT 1,
    allowed_formats VARCHAR(100) NOT NULL DEFAULT 'pdf,jpg,jpeg,png',
    max_size_mb INT NOT NULL DEFAULT 5,
    expected_canonical_fields_json JSON DEFAULT NULL,
    display_order INT NOT NULL DEFAULT 0,
    UNIQUE KEY uq_service_doc (service_id, doc_type),
    CONSTRAINT fk_dr_service FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE field_aliases (
    id INT AUTO_INCREMENT PRIMARY KEY,
    canonical_key VARCHAR(100) NOT NULL,
    alias_label VARCHAR(180) NOT NULL,
    service_id INT DEFAULT NULL,
    doc_type VARCHAR(80) DEFAULT NULL,
    confidence VARCHAR(20) NOT NULL DEFAULT 'confirmed',
    alias_version INT NOT NULL DEFAULT 1,
    notes VARCHAR(300) DEFAULT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_fa_canonical (canonical_key),
    INDEX idx_fa_alias (alias_label),
    CONSTRAINT fk_fa_service FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE applications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reference_number VARCHAR(40) NOT NULL UNIQUE,
    user_id INT NOT NULL,
    service_id INT NOT NULL,
    service_version_id INT DEFAULT NULL,
    rule_version_number INT NOT NULL DEFAULT 1,
    status VARCHAR(40) NOT NULL DEFAULT 'draft',
    readiness_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    readiness_category VARCHAR(60) NOT NULL DEFAULT 'Major Corrections Required',
    last_validated_at DATETIME DEFAULT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_app_user (user_id),
    INDEX idx_app_service (service_id),
    INDEX idx_app_status (status),
    CONSTRAINT fk_app_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_app_service FOREIGN KEY (service_id) REFERENCES services(id),
    CONSTRAINT fk_app_sv FOREIGN KEY (service_version_id) REFERENCES service_versions(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE application_field_values (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    field_key VARCHAR(100) NOT NULL,
    value TEXT,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_app_field (application_id, field_key),
    CONSTRAINT fk_afv_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE uploaded_documents (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    doc_type VARCHAR(80) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename VARCHAR(255) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    file_size_bytes INT NOT NULL,
    file_sha256 VARCHAR(64) NOT NULL,
    page_count INT NOT NULL DEFAULT 1,
    quality_status VARCHAR(30) NOT NULL DEFAULT 'pending',
    quality_score DECIMAL(5,2) DEFAULT NULL,
    quality_issues_json JSON DEFAULT NULL,
    ocr_engine VARCHAR(60) DEFAULT NULL,
    ocr_confidence DECIMAL(5,2) DEFAULT NULL,
    raw_text LONGTEXT DEFAULT NULL,
    is_processed TINYINT(1) NOT NULL DEFAULT 0,
    uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ud_app (application_id),
    INDEX idx_ud_sha (file_sha256),
    CONSTRAINT fk_ud_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE extracted_document_data (
    id INT AUTO_INCREMENT PRIMARY KEY,
    document_id INT NOT NULL,
    original_label VARCHAR(180) NOT NULL,
    canonical_key VARCHAR(100) DEFAULT NULL,
    extracted_value TEXT,
    confidence DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    mapping_status VARCHAR(30) NOT NULL DEFAULT 'mapped',
    alias_version INT NOT NULL DEFAULT 1,
    needs_manual_review TINYINT(1) NOT NULL DEFAULT 0,
    INDEX idx_edd_doc (document_id),
    INDEX idx_edd_canonical (canonical_key),
    CONSTRAINT fk_edd_doc FOREIGN KEY (document_id) REFERENCES uploaded_documents(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE validation_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    rule_version_number INT NOT NULL DEFAULT 1,
    alias_version_number INT NOT NULL DEFAULT 1,
    readiness_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    readiness_category VARCHAR(60) NOT NULL,
    score_breakdown_json JSON DEFAULT NULL,
    summary_json JSON DEFAULT NULL,
    triggered_by INT DEFAULT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_vs_app (application_id),
    CONSTRAINT fk_vs_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
    CONSTRAINT fk_vs_user FOREIGN KEY (triggered_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE validation_results (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    field_key VARCHAR(100) DEFAULT NULL,
    canonical_key VARCHAR(100) DEFAULT NULL,
    category VARCHAR(40) NOT NULL,
    status VARCHAR(30) NOT NULL,
    severity VARCHAR(20) NOT NULL DEFAULT 'info',
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    explanation TEXT,
    recommended_action TEXT,
    evidence_json JSON DEFAULT NULL,
    INDEX idx_vr_session (session_id),
    CONSTRAINT fk_vres_session FOREIGN KEY (session_id) REFERENCES validation_sessions(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE field_comparisons (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    comparison_type VARCHAR(30) NOT NULL,
    canonical_key VARCHAR(100) NOT NULL,
    source_a_name VARCHAR(150) NOT NULL,
    source_a_label VARCHAR(180) NOT NULL,
    source_a_value TEXT,
    source_b_name VARCHAR(150) NOT NULL,
    source_b_label VARCHAR(180) NOT NULL,
    source_b_value TEXT,
    result VARCHAR(30) NOT NULL,
    similarity_score DECIMAL(5,2) DEFAULT NULL,
    mapping_confidence VARCHAR(20) NOT NULL DEFAULT 'confirmed',
    alias_version INT NOT NULL DEFAULT 1,
    explanation TEXT,
    recommended_action TEXT,
    INDEX idx_fc_session (session_id),
    CONSTRAINT fk_fc_session FOREIGN KEY (session_id) REFERENCES validation_sessions(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE correction_suggestions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    session_id INT NOT NULL,
    field_key VARCHAR(100) NOT NULL,
    canonical_key VARCHAR(100) DEFAULT NULL,
    current_value TEXT,
    suggested_value TEXT,
    source_document VARCHAR(180) DEFAULT NULL,
    error_type VARCHAR(80) NOT NULL,
    severity VARCHAR(20) NOT NULL DEFAULT 'medium',
    reason TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    decision VARCHAR(30) NOT NULL DEFAULT 'pending',
    decided_at DATETIME DEFAULT NULL,
    INDEX idx_cs_app (application_id),
    INDEX idx_cs_session (session_id),
    CONSTRAINT fk_cs_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
    CONSTRAINT fk_cs_session FOREIGN KEY (session_id) REFERENCES validation_sessions(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE correction_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    suggestion_id INT DEFAULT NULL,
    field_key VARCHAR(100) NOT NULL,
    previous_value TEXT,
    updated_value TEXT,
    source_of_suggestion VARCHAR(180) DEFAULT NULL,
    decision VARCHAR(30) NOT NULL,
    user_id INT DEFAULT NULL,
    notes VARCHAR(400) DEFAULT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ch_app (application_id),
    CONSTRAINT fk_ch_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
    CONSTRAINT fk_ch_suggestion FOREIGN KEY (suggestion_id) REFERENCES correction_suggestions(id) ON DELETE SET NULL,
    CONSTRAINT fk_ch_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT DEFAULT NULL,
    application_ref VARCHAR(40) DEFAULT NULL,
    user_id INT DEFAULT NULL,
    actor_role VARCHAR(30) DEFAULT NULL,
    event_type VARCHAR(80) NOT NULL,
    rule_version_number INT DEFAULT NULL,
    summary VARCHAR(500) NOT NULL,
    metadata_json JSON DEFAULT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_al_app (application_id),
    INDEX idx_al_event (event_type),
    INDEX idx_al_created (created_at)
) ENGINE=InnoDB;

CREATE TABLE application_reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    session_id INT NOT NULL,
    report_number VARCHAR(50) NOT NULL UNIQUE,
    file_path VARCHAR(300) DEFAULT NULL,
    readiness_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    created_by INT DEFAULT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ar_app (application_id),
    CONSTRAINT fk_ar_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
    CONSTRAINT fk_ar_session FOREIGN KEY (session_id) REFERENCES validation_sessions(id) ON DELETE CASCADE,
    CONSTRAINT fk_ar_user FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE translations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    lang_code VARCHAR(5) NOT NULL,
    t_key VARCHAR(150) NOT NULL,
    t_value TEXT NOT NULL,
    category VARCHAR(60) NOT NULL DEFAULT 'ui',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_lang_key (lang_code, t_key),
    INDEX idx_tr_lang (lang_code)
) ENGINE=InnoDB;
