-- =============================================================
-- TEXT SENTIMENT ANALYSIS SYSTEM - MySQL DDL Schema
-- =============================================================

CREATE DATABASE IF NOT EXISTS sentiment_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE sentiment_db;

-- =============================================================
-- TABLE: users
-- =============================================================
CREATE TABLE IF NOT EXISTS users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    full_name     VARCHAR(150)    NOT NULL,
    username      VARCHAR(80)     NOT NULL UNIQUE,
    email         VARCHAR(120)    NOT NULL UNIQUE,
    password_hash VARCHAR(256)    NOT NULL,
    role          ENUM('admin', 'manager', 'user') NOT NULL DEFAULT 'user',
    is_active     TINYINT(1)      NOT NULL DEFAULT 1,
    created_at    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login    DATETIME        NULL,
    avatar        VARCHAR(255)    NULL,
    INDEX idx_users_email    (email),
    INDEX idx_users_username (username),
    INDEX idx_users_role     (role)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================
-- TABLE: categories
-- =============================================================
CREATE TABLE IF NOT EXISTS categories (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL UNIQUE,
    description TEXT         NULL,
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================
-- TABLE: products
-- =============================================================
CREATE TABLE IF NOT EXISTS products (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(200)  NOT NULL,
    category_id INT           NOT NULL,
    description TEXT          NULL,
    image_url   VARCHAR(500)  NULL,
    product_url VARCHAR(500)  NULL,
    brand       VARCHAR(100)  NULL,
    price       DECIMAL(10,2) NULL,
    created_by  INT           NOT NULL,
    is_active   TINYINT(1)    NOT NULL DEFAULT 1,
    created_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
    FOREIGN KEY (created_by)  REFERENCES users(id)      ON DELETE RESTRICT,
    INDEX idx_products_category (category_id),
    INDEX idx_products_name     (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================
-- TABLE: reviews
-- =============================================================
CREATE TABLE IF NOT EXISTS reviews (
    id                  INT AUTO_INCREMENT PRIMARY KEY,
    product_id          INT          NOT NULL,
    user_id             INT          NULL,
    reviewer_name       VARCHAR(150) NULL,
    reviewer_email      VARCHAR(120) NULL,
    raw_text            TEXT         NOT NULL,
    cleaned_text        TEXT         NULL,
    rating              TINYINT      NULL CHECK (rating BETWEEN 1 AND 5),
    sentiment_label     ENUM('positive','negative','neutral') NULL,
    positive_score      FLOAT        NULL,
    negative_score      FLOAT        NULL,
    neutral_score       FLOAT        NULL,
    confidence          FLOAT        NULL,
    source              ENUM('manual','csv','excel','api','scraper','live_link') NOT NULL DEFAULT 'manual',
    batch_id            VARCHAR(64)  NULL,
    is_flagged          TINYINT(1)   NOT NULL DEFAULT 0,
    flag_reason         VARCHAR(255) NULL,
    created_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at        DATETIME     NULL,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id)    REFERENCES users(id)    ON DELETE SET NULL,
    INDEX idx_reviews_product   (product_id),
    INDEX idx_reviews_sentiment (sentiment_label),
    INDEX idx_reviews_batch     (batch_id),
    INDEX idx_reviews_created   (created_at),
    INDEX idx_reviews_flagged   (is_flagged)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================
-- TABLE: aspect_keywords (Problem Detector Cache)
-- =============================================================
CREATE TABLE IF NOT EXISTS aspect_keywords (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    product_id  INT          NOT NULL,
    aspect      VARCHAR(100) NOT NULL,
    keyword     VARCHAR(100) NOT NULL,
    frequency   INT          NOT NULL DEFAULT 1,
    last_seen   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    UNIQUE KEY uq_aspect_keyword (product_id, aspect, keyword),
    INDEX idx_aspect_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================
-- TABLE: reports
-- =============================================================
CREATE TABLE IF NOT EXISTS reports (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    product_id   INT          NULL,
    generated_by INT          NOT NULL,
    report_type  ENUM('pdf','csv','excel') NOT NULL DEFAULT 'pdf',
    file_path    VARCHAR(500) NOT NULL,
    parameters   JSON         NULL,
    created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id)   REFERENCES products(id) ON DELETE SET NULL,
    FOREIGN KEY (generated_by) REFERENCES users(id)    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================
-- SEED DATA
-- =============================================================
INSERT IGNORE INTO categories (name, description) VALUES
    ('Electronics',   'Consumer electronic devices and accessories'),
    ('Mobile Phones', 'Smartphones and feature phones'),
    ('Laptops',       'Portable computing devices'),
    ('Home Appliances','Kitchen and household appliances'),
    ('Clothing',      'Apparel, footwear, and fashion accessories'),
    ('Books',         'Physical and digital books'),
    ('Toys & Games',  'Children toys and board games'),
    ('Sports',        'Sports equipment and fitness gear');

-- Default Admin user  (password: Admin@1234 — bcrypt hash below is illustrative;
--   the app will generate the real hash via Werkzeug on first run via seed script)
INSERT IGNORE INTO users (full_name, username, email, password_hash, role) VALUES
    ('System Admin', 'admin', 'admin@sentimentiq.com',
     'pbkdf2:sha256:600000$placeholder$placeholder', 'admin'),
    ('Demo Manager', 'manager', 'manager@sentimentiq.com',
     'pbkdf2:sha256:600000$placeholder$placeholder', 'manager');
