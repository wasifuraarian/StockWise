-- StockWise - Shop & Inventory Management System (CSE470, Group 6)
-- COMPLETE MySQL / MariaDB schema in ONE file, generated from backend/app/models.
--
-- Includes: catalog (brands, categories, units), products, restock orders,
-- fleet (drivers, vehicles), shipments + shipment events, locations and
-- per-location stock, stock counts, and users with roles.
--
-- Use for a NEW / empty database (it DROPS and recreates every table below):
--     mysql -u root -P 3307 < database/schema.sql
--
-- Already have a database with data? Do NOT run this file; run
-- database/migrations/2026_wasifur_product_catalogue_and_stock_count.sql instead.
-- (The backend also creates any missing table by itself when it starts.)

CREATE DATABASE IF NOT EXISTS stockwise
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE stockwise;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `alerts`;
DROP TABLE IF EXISTS `shipment_events`;
DROP TABLE IF EXISTS `stock_counts`;
DROP TABLE IF EXISTS `shipments`;
DROP TABLE IF EXISTS `restock_items`;
DROP TABLE IF EXISTS `location_stocks`;
DROP TABLE IF EXISTS `vehicles`;
DROP TABLE IF EXISTS `products`;
DROP TABLE IF EXISTS `users`;
DROP TABLE IF EXISTS `units`;
DROP TABLE IF EXISTS `restock_orders`;
DROP TABLE IF EXISTS `locations`;
DROP TABLE IF EXISTS `drivers`;
DROP TABLE IF EXISTS `categories`;
DROP TABLE IF EXISTS `brands`;

SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE brands (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(80) NOT NULL, 
	description TEXT, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE categories (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(80) NOT NULL, 
	description TEXT, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE drivers (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	full_name VARCHAR(100) NOT NULL, 
	phone VARCHAR(20) NOT NULL, 
	license_number VARCHAR(40) NOT NULL, 
	license_expiry DATE, 
	status VARCHAR(20) NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (license_number)
);

CREATE TABLE locations (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(100) NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	is_primary BOOL NOT NULL, 
	is_active BOOL NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE restock_orders (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_number VARCHAR(20) NOT NULL, 
	shop_name VARCHAR(100) NOT NULL, 
	requested_by VARCHAR(80) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	notes TEXT, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (order_number)
);

CREATE TABLE units (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(50) NOT NULL, 
	symbol VARCHAR(10) NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (name), 
	UNIQUE (symbol)
);

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	full_name VARCHAR(120) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	is_active BOOL NOT NULL, 
	`role` VARCHAR(30) NOT NULL DEFAULT 'CASHIER', 
	last_login_at DATETIME, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (email)
);

CREATE TABLE products (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	sku VARCHAR(40) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	description TEXT, 
	category_id INTEGER, 
	brand_id INTEGER, 
	unit_id INTEGER, 
	cost_price NUMERIC(10, 2) NOT NULL, 
	selling_price NUMERIC(10, 2) NOT NULL, 
	stock_quantity INTEGER NOT NULL, 
	reorder_level INTEGER NOT NULL, 
	expiry_date DATE, 
	track_expiry BOOL NOT NULL DEFAULT 0, 
	expiry_alert_days INTEGER NOT NULL DEFAULT 30, 
	photo MEDIUMTEXT, 
	is_active BOOL NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (sku), 
	FOREIGN KEY(category_id) REFERENCES categories (id), 
	FOREIGN KEY(brand_id) REFERENCES brands (id), 
	FOREIGN KEY(unit_id) REFERENCES units (id)
);

CREATE TABLE vehicles (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	plate_number VARCHAR(20) NOT NULL, 
	model VARCHAR(80) NOT NULL, 
	capacity_kg INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	driver_id INTEGER, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (plate_number), 
	FOREIGN KEY(driver_id) REFERENCES drivers (id)
);

CREATE TABLE location_stocks (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	location_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_location_product UNIQUE (location_id, product_id), 
	FOREIGN KEY(location_id) REFERENCES locations (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
CREATE INDEX ix_location_stocks_location_id ON location_stocks (location_id);
CREATE INDEX ix_location_stocks_product_id ON location_stocks (product_id);

CREATE TABLE restock_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	note VARCHAR(255), 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES restock_orders (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
CREATE INDEX ix_restock_items_product_id ON restock_items (product_id);

CREATE TABLE shipments (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	shipment_number VARCHAR(20) NOT NULL, 
	origin VARCHAR(100) NOT NULL, 
	destination VARCHAR(100) NOT NULL, 
	weight_kg INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	vehicle_id INTEGER, 
	driver_id INTEGER, 
	delivery_date DATE, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (shipment_number), 
	FOREIGN KEY(vehicle_id) REFERENCES vehicles (id), 
	FOREIGN KEY(driver_id) REFERENCES drivers (id)
);

CREATE TABLE stock_counts (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	count_number VARCHAR(20) NOT NULL, 
	product_id INTEGER NOT NULL, 
	location_id INTEGER NOT NULL, 
	system_quantity INTEGER NOT NULL, 
	counted_quantity INTEGER NOT NULL, 
	difference INTEGER NOT NULL, 
	reason VARCHAR(255), 
	counted_by VARCHAR(80) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	reviewed_by VARCHAR(80), 
	reviewed_at DATETIME, 
	review_note VARCHAR(255), 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (count_number), 
	FOREIGN KEY(product_id) REFERENCES products (id), 
	FOREIGN KEY(location_id) REFERENCES locations (id)
);
CREATE INDEX ix_stock_counts_location_id ON stock_counts (location_id);
CREATE INDEX ix_stock_counts_product_id ON stock_counts (product_id);

CREATE TABLE shipment_events (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	shipment_id INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	FOREIGN KEY(shipment_id) REFERENCES shipments (id) ON DELETE CASCADE
);

-- Default stock locations (a stock count is always taken at one location).
INSERT IGNORE INTO locations (name, kind, is_primary, is_active) VALUES
  ('Main Warehouse', 'WAREHOUSE', 1, 1),
  ('StockWise Dhanmondi Branch', 'SHOP', 0, 1),
  ('StockWise Uttara Branch', 'SHOP', 0, 1);


-- Persisted low-stock and expiry alert inbox.
CREATE TABLE alerts (
    id INTEGER NOT NULL AUTO_INCREMENT,
    product_id INTEGER NOT NULL,
    location_id INTEGER NOT NULL,
    alert_type VARCHAR(30) NOT NULL,
    severity VARCHAR(15) NOT NULL,
    title VARCHAR(120) NOT NULL,
    message TEXT NOT NULL,
    current_quantity INTEGER,
    threshold_quantity INTEGER,
    expiry_date DATE,
    days_remaining INTEGER,
    is_read BOOL NOT NULL DEFAULT 0,
    is_active BOOL NOT NULL DEFAULT 1,
    resolved_at DATETIME,
    created_at DATETIME NOT NULL DEFAULT (now()),
    updated_at DATETIME NOT NULL DEFAULT (now()),
    PRIMARY KEY (id),
    CONSTRAINT uq_alert_product_location_type UNIQUE (product_id, location_id, alert_type),
    FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE,
    FOREIGN KEY (location_id) REFERENCES locations (id) ON DELETE CASCADE,
    INDEX ix_alerts_product_id (product_id),
    INDEX ix_alerts_location_id (location_id),
    INDEX ix_alerts_alert_type (alert_type),
    INDEX ix_alerts_is_active (is_active)
);
