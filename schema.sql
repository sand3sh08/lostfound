-- ============================================================
--  Lost & Found Management System v3 — Full Schema
--  Run this fresh: DROP old DB first if upgrading
-- ============================================================

CREATE DATABASE IF NOT EXISTS lnf_system
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE lnf_system;

-- ── USERS (citizens) ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  username   VARCHAR(100) NOT NULL,
  email      VARCHAR(150) NOT NULL UNIQUE,
  password   VARCHAR(255) NOT NULL,
  address    TEXT,
  contact    VARCHAR(20),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ── POLICE STATIONS (branches) ───────────────────────────────
-- Each row = one real police station branch with its own login
CREATE TABLE IF NOT EXISTS police_stations (
  id           INT AUTO_INCREMENT PRIMARY KEY,
  station_name VARCHAR(200) NOT NULL UNIQUE,
  email        VARCHAR(150) NOT NULL UNIQUE,
  password     VARCHAR(100) NOT NULL DEFAULT 'Station@123',
  city         VARCHAR(100),
  address      TEXT,
  contact      VARCHAR(20),
  created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Seed with sample stations (edit/add more to match your area)
INSERT IGNORE INTO police_stations (station_name, email, city, contact) VALUES
  ('Udupi Town Police Station',        'udupi@police.lnf.gov',        'Udupi', '0820-2526444'),
  ('Manipal Police Station',           'manipal@police.lnf.gov',      'Udupi', '0820-2570444'),
  ('Malpe Police Station',             'malpe@police.lnf.gov',        'Udupi', '0820-2531444'),
  ('Kapu Police Station',              'kapu@police.lnf.gov',         'Udupi', '0820-2551444'),
  ('Padubidri Police Station',         'padubidri@police.lnf.gov',    'Udupi', '0820-2590444'),
  ('Kundapura Police Station',         'kundapura@police.lnf.gov',    'Udupi', '08254-230444'),
  ('Byndoor Police Station',           'byndoor@police.lnf.gov',      'Udupi', '08254-251444'),
  ('Kollur Police Station',            'kollur@police.lnf.gov',       'Udupi', '08254-258444'),
  ('Hebri Police Station',             'hebri@police.lnf.gov',        'Udupi', '08253-250444'),
  ('Brahmavar Police Station',         'brahmavar@police.lnf.gov',    'Udupi', '0820-2560444'),
  ('Shirva Police Station',            'shirva@police.lnf.gov',       'Udupi', '0820-2555444'),
  ('Karkala Police Station',           'karkala@police.lnf.gov',      'Udupi', '08258-230444'),
  ('Ajekar Police Station',            'ajekar@police.lnf.gov',       'Udupi', '08258-270444'),
  ('Belman Police Station',            'belman@police.lnf.gov',       'Udupi', '08258-260444'),
  ('Gangolli Police Station',          'gangolli@police.lnf.gov',     'Udupi', '08254-241444');
-- ── ITEMS (reports) ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS items (
  id                INT AUTO_INCREMENT PRIMARY KEY,
  user_id           INT NOT NULL,
  report_type       ENUM('Lost','Found') NOT NULL,
  item_name         VARCHAR(200) NOT NULL,
  item_category     VARCHAR(100) NOT NULL,
  item_date         DATE NOT NULL,
  item_location     VARCHAR(255) NOT NULL,
  police_station    VARCHAR(200) NOT NULL,           -- text typed by user
  station_id        INT DEFAULT NULL,                -- matched station FK
  description       TEXT,
  file_path         VARCHAR(300),
  reporter_email    VARCHAR(150),
  reporter_name     VARCHAR(100),
  reporter_contact  VARCHAR(20),
  reporter_address  TEXT,
  status            ENUM(
    'Pending',       -- just submitted
    'Reviewing',  -- validation in progress
    'Rejected',   -- flagged as invalid/incomplete
    'Approved',      -- admin approved → routed to police station
    'Admin_Rejected',-- admin manually rejected
    'Investigating', -- police station is working on it
    'Item_Found',    -- police found the item
    'Not_Found',     -- case closed, item not recovered
    'Closed',        -- fully closed
    'Claimed'        -- successfully collected by user
  ) DEFAULT 'Pending',
  verdict        TEXT,           -- analysis text
  score          TINYINT DEFAULT NULL,  -- 0-100 confidence score
  admin_note        TEXT,
  police_note       TEXT,           -- station's update notes
  claimant_name     VARCHAR(200),   -- person who collected the item
  claimant_contact  VARCHAR(20),
  claimant_address  TEXT,
  claimant_photo    VARCHAR(300),   -- photo taken at the station
  claimed_at        TIMESTAMP NULL, -- when it was claimed
  created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id)    REFERENCES users(id)           ON DELETE CASCADE,
  FOREIGN KEY (station_id) REFERENCES police_stations(id) ON DELETE SET NULL
);



-- ── NOTIFICATIONS ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS notifications (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  user_id    INT NOT NULL,
  item_id    INT NOT NULL,
  message    TEXT NOT NULL,
  is_read    BOOLEAN DEFAULT FALSE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE CASCADE
);


-- ── CLAIM HISTORY (Persistent Audits) ─────────────────────────
CREATE TABLE IF NOT EXISTS claimed_records (
  id               INT AUTO_INCREMENT PRIMARY KEY,
  item_id          INT,              
  item_name        VARCHAR(200),
  item_category    VARCHAR(100),
  claimant_name    VARCHAR(200),
  claimant_contact VARCHAR(20),
  claimant_address TEXT,
  claimant_photo   VARCHAR(300),
  station_id       INT,             
  user_id          INT,              
  claimed_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
