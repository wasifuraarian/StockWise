-- StockWise - Shop & Inventory Management System (CSE470, Group 6)
-- Sprint 1 MySQL 8 schema, generated from backend/app/models.
-- Apply with:  mysql -u root -p < database/schema.sql

CREATE DATABASE IF NOT EXISTS stockwise
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE stockwise;

SET NAMES utf8mb4;

DROP TABLE IF EXISTS `stock_counts`;
DROP TABLE IF EXISTS `users`;
DROP TABLE IF EXISTS `restock_items`;
DROP TABLE IF EXISTS `vehicles`;
DROP TABLE IF EXISTS `products`;
DROP TABLE IF EXISTS `units`;
DROP TABLE IF EXISTS `restock_orders`;
DROP TABLE IF EXISTS `drivers`;
DROP TABLE IF EXISTS `categories`;
DROP TABLE IF EXISTS `brands`;

CREATE TABLE brands (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(80) NOT NULL, 
	description TEXT, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE categories (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(80) NOT NULL, 
	description TEXT, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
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
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	UNIQUE (license_number)
);

CREATE TABLE restock_orders (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_number VARCHAR(20) NOT NULL, 
	shop_name VARCHAR(100) NOT NULL, 
	requested_by VARCHAR(80) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	notes TEXT, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	UNIQUE (order_number)
);

CREATE TABLE units (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(50) NOT NULL, 
	symbol VARCHAR(10) NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	UNIQUE (name), 
	UNIQUE (symbol)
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
	is_active BOOL NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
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
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	UNIQUE (plate_number), 
	FOREIGN KEY(driver_id) REFERENCES drivers (id)
);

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

CREATE TABLE stock_counts (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	count_number VARCHAR(20) NOT NULL, 
	product_id INTEGER NOT NULL, 
	system_quantity INTEGER NOT NULL, 
	counted_quantity INTEGER NOT NULL, 
	difference INTEGER NOT NULL, 
	reason VARCHAR(255), 
	counted_by VARCHAR(80) NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	UNIQUE (count_number), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	full_name VARCHAR(120) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	is_active BOOL NOT NULL, 
	last_login_at DATETIME, 
	created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, 
	PRIMARY KEY (id), 
	UNIQUE (email)
);

CREATE INDEX ix_restock_items_product_id ON restock_items (product_id);
CREATE INDEX ix_stock_counts_product_id ON stock_counts (product_id);
