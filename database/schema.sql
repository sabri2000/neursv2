-- =====================================================
-- NEUROSECURE HOSPITAL SYSTEM - SCHEMA COMPLET
-- =====================================================
-- À importer dans phpMyAdmin pour créer toutes les tables
-- =====================================================

-- Supprimer les tables si elles existent (ordre inverse pour les clés étrangères)
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `SystemLogs`;
DROP TABLE IF EXISTS `MedicalRecords`;
DROP TABLE IF EXISTS `Appointments`;
DROP TABLE IF EXISTS `Patients`;
DROP TABLE IF EXISTS `Doctors`;
DROP TABLE IF EXISTS `Users`;

SET FOREIGN_KEY_CHECKS = 1;

-- -----------------------------------------------------
-- Table `Users` (Authentification centrale)
-- -----------------------------------------------------
CREATE TABLE `Users` (
    `user_id` INT NOT NULL AUTO_INCREMENT,
    `email` VARCHAR(255) NOT NULL UNIQUE,
    `password_hash` VARCHAR(255) NOT NULL,
    `role` ENUM('patient', 'doctor', 'admin') NOT NULL DEFAULT 'patient',
    `is_active` BOOLEAN NOT NULL DEFAULT TRUE,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `last_login` TIMESTAMP NULL,
    PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Index pour accélérer les recherches par email (login)
CREATE INDEX `idx_users_email` ON `Users` (`email`);

-- -----------------------------------------------------
-- Table `Patients` (Données démographiques et médicales)
-- -----------------------------------------------------
CREATE TABLE `Patients` (
    `patient_id` INT NOT NULL AUTO_INCREMENT,
    `user_id` INT NOT NULL UNIQUE,
    `first_name` VARCHAR(100) NOT NULL,
    `last_name` VARCHAR(100) NOT NULL,
    `date_of_birth` DATE NOT NULL,
    `phone` VARCHAR(20) NOT NULL,
    `address` TEXT,
    `blood_type` VARCHAR(5),
    `allergies` TEXT,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`patient_id`),
    FOREIGN KEY (`user_id`) REFERENCES `Users`(`user_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------
-- Table `Doctors` (Spécialités et disponibilités)
-- -----------------------------------------------------
CREATE TABLE `Doctors` (
    `doctor_id` INT NOT NULL AUTO_INCREMENT,
    `user_id` INT NOT NULL UNIQUE,
    `first_name` VARCHAR(100) NOT NULL,
    `last_name` VARCHAR(100) NOT NULL,
    `specialty` VARCHAR(150) NOT NULL,
    `license_number` VARCHAR(50) NOT NULL UNIQUE,
    `phone` VARCHAR(20) NOT NULL,
    `consultation_fee` DECIMAL(10,2),
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`doctor_id`),
    FOREIGN KEY (`user_id`) REFERENCES `Users`(`user_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------
-- Table `Appointments` (Gestion des rendez-vous)
-- -----------------------------------------------------
CREATE TABLE `Appointments` (
    `appointment_id` INT NOT NULL AUTO_INCREMENT,
    `patient_id` INT NOT NULL,
    `doctor_id` INT NOT NULL,
    `appointment_date` DATETIME NOT NULL,
    `status` ENUM('scheduled', 'completed', 'cancelled', 'no_show') NOT NULL DEFAULT 'scheduled',
    `reason` TEXT,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`appointment_id`),
    FOREIGN KEY (`patient_id`) REFERENCES `Patients`(`patient_id`) ON DELETE CASCADE,
    FOREIGN KEY (`doctor_id`) REFERENCES `Doctors`(`doctor_id`) ON DELETE CASCADE,
    UNIQUE KEY `unique_doctor_slot` (`doctor_id`, `appointment_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX `idx_appointments_date` ON `Appointments` (`appointment_date`);

-- -----------------------------------------------------
-- Table `MedicalRecords` (Dossiers médicaux)
-- -----------------------------------------------------
CREATE TABLE `MedicalRecords` (
    `record_id` INT NOT NULL AUTO_INCREMENT,
    `patient_id` INT NOT NULL,
    `doctor_id` INT NOT NULL,
    `diagnosis` TEXT NOT NULL,
    `prescription` TEXT,
    `notes` TEXT,
    `record_date` DATE NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`record_id`),
    FOREIGN KEY (`patient_id`) REFERENCES `Patients`(`patient_id`) ON DELETE CASCADE,
    FOREIGN KEY (`doctor_id`) REFERENCES `Doctors`(`doctor_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX `idx_records_patient` ON `MedicalRecords` (`patient_id`);

-- -----------------------------------------------------
-- Table `SystemLogs` (Pour la sécurité et la maintenance)
-- -----------------------------------------------------
CREATE TABLE `SystemLogs` (
    `log_id` BIGINT NOT NULL AUTO_INCREMENT,
    `user_id` INT NULL,
    `action` VARCHAR(100) NOT NULL,
    `ip_address` VARCHAR(45) NOT NULL,
    `details` TEXT,
    `timestamp` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`log_id`),
    FOREIGN KEY (`user_id`) REFERENCES `Users`(`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX `idx_logs_time_action` ON `SystemLogs` (`timestamp`, `action`);

-- =====================================================
-- DONNÉES DE TEST (Optionnelles - à exécuter après création)
-- =====================================================

-- Insertion d'un administrateur par défaut (mot de passe: Admin123!)
-- Le hash bcrypt correspond à "Admin123!"
INSERT INTO `Users` (`email`, `password_hash`, `role`, `is_active`) VALUES
('admin@neurosecure.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYjfqFqNqWv2', 'admin', TRUE);

-- Insertion d'un médecin test (mot de passe: Doctor123!)
INSERT INTO `Users` (`email`, `password_hash`, `role`, `is_active`) VALUES
('doctor@neurosecure.com', '$2b$12$wUwZ5YpHZ5YpHZ5YpHZ5YuVXpEaJGJqWxQYvZxYvZxYvZxYvZxYvZ', 'doctor', TRUE);

-- Insertion d'un patient test (mot de passe: Patient123!)
INSERT INTO `Users` (`email`, `password_hash`, `role`, `is_active`) VALUES
('patient@neurosecure.com', '$2b$12$tTtY5ZpHZ5YpHZ5YpHZ5YufWpEaJGJqWxQYvZxYvZxYvZxYvZxYvZ', 'patient', TRUE);

-- Note: Les mots de passe hash sont des exemples.
-- Pour créer des comptes fonctionnels, utilisez l'interface d'inscription.