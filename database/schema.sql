-- StockWise - Shop & Inventory Management System (CSE470, Group 6)
-- COMPLETE MySQL / MariaDB schema in ONE file, generated from backend/app/models.
--
-- 31 tables: catalog, products, locations and per-location stock, stock counts,
-- low-stock/expiry alerts with per-location thresholds and batches, restock orders, stock transfers between locations,
-- POS sales, sales returns, suppliers and purchase orders, shipments, vehicles and drivers, users.
--
-- Use for a NEW / empty database. It DROPS and recreates every table below:
--     mysql -u root -P 3307 < database/schema.sql
--
-- Already have a database with data? Do NOT run this file. Just start the app
-- (start.cmd): it creates any missing table by itself and keeps your data.
-- database/migrations/ holds the same additions as plain SQL if you prefer to run them by hand.

CREATE DATABASE IF NOT EXISTS stockwise
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE stockwise;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `stock_transfer_items`;
DROP TABLE IF EXISTS `stock_transfers`;
DROP TABLE IF EXISTS `restock_items`;
DROP TABLE IF EXISTS `shipment_notifications`;
DROP TABLE IF EXISTS `shipment_events`;
DROP TABLE IF EXISTS `restock_orders`;
DROP TABLE IF EXISTS `shipments`;
DROP TABLE IF EXISTS `goods_receipt_items`;
DROP TABLE IF EXISTS `vehicles`;
DROP TABLE IF EXISTS `supplier_products`;
DROP TABLE IF EXISTS `stock_thresholds`;
DROP TABLE IF EXISTS `stock_counts`;
DROP TABLE IF EXISTS `stock_batches`;
DROP TABLE IF EXISTS `sale_payments`;
DROP TABLE IF EXISTS `sale_return_items`;
DROP TABLE IF EXISTS `sale_returns`;
DROP TABLE IF EXISTS `sale_items`;
DROP TABLE IF EXISTS `purchase_order_items`;
DROP TABLE IF EXISTS `location_stocks`;
DROP TABLE IF EXISTS `goods_receipts`;
DROP TABLE IF EXISTS `alerts`;
DROP TABLE IF EXISTS `sales`;
DROP TABLE IF EXISTS `purchase_orders`;
DROP TABLE IF EXISTS `products`;
DROP TABLE IF EXISTS `drivers`;
DROP TABLE IF EXISTS `users`;
DROP TABLE IF EXISTS `units`;
DROP TABLE IF EXISTS `suppliers`;
DROP TABLE IF EXISTS `locations`;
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

CREATE TABLE locations (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(100) NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	is_primary BOOL NOT NULL, 
	is_active BOOL NOT NULL, 
	address VARCHAR(255), 
	phone VARCHAR(30), 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE suppliers (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	code VARCHAR(20), 
	name VARCHAR(120) NOT NULL, 
	contact_person VARCHAR(100), 
	email VARCHAR(120), 
	phone VARCHAR(30), 
	address TEXT, 
	payment_terms VARCHAR(30) NOT NULL, 
	is_active BOOL NOT NULL, 
	total_deliveries INTEGER NOT NULL, 
	on_time_deliveries INTEGER NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (code), 
	UNIQUE (name)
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
	phone VARCHAR(30), 
	location_id INTEGER, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (email), 
	FOREIGN KEY(location_id) REFERENCES locations (id) ON DELETE SET NULL
);
CREATE INDEX ix_users_location_id ON users (location_id);

CREATE TABLE drivers (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	full_name VARCHAR(100) NOT NULL, 
	phone VARCHAR(20) NOT NULL, 
	license_number VARCHAR(40) NOT NULL, 
	license_expiry DATE, 
	status VARCHAR(20) NOT NULL, 
	user_id INTEGER, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (license_number), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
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

CREATE TABLE purchase_orders (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	po_number VARCHAR(20) NOT NULL, 
	supplier_id INTEGER NOT NULL, 
	location_id INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	expected_date DATE, 
	payment_terms VARCHAR(30), 
	notes TEXT, 
	rfq_id INTEGER, 
	created_by VARCHAR(80), 
	sent_by VARCHAR(80), 
	sent_at DATETIME, 
	received_at DATETIME, 
	cancelled_at DATETIME, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (po_number), 
	FOREIGN KEY(supplier_id) REFERENCES suppliers (id), 
	FOREIGN KEY(location_id) REFERENCES locations (id)
);
CREATE INDEX ix_purchase_orders_location_id ON purchase_orders (location_id);
CREATE INDEX ix_purchase_orders_rfq_id ON purchase_orders (rfq_id);
CREATE INDEX ix_purchase_orders_status ON purchase_orders (status);
CREATE INDEX ix_purchase_orders_supplier_id ON purchase_orders (supplier_id);

CREATE TABLE sales (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	invoice_number VARCHAR(24) NOT NULL, 
	location_id INTEGER NOT NULL, 
	cashier_user_id INTEGER, 
	cashier_name VARCHAR(120) NOT NULL, 
	customer_name VARCHAR(120), 
	customer_phone VARCHAR(30), 
	customer_email VARCHAR(255), 
	status VARCHAR(20) NOT NULL, 
	subtotal NUMERIC(12, 2) NOT NULL, 
	discount_type VARCHAR(15) NOT NULL, 
	discount_value NUMERIC(12, 2) NOT NULL, 
	discount_amount NUMERIC(12, 2) NOT NULL, 
	taxable_amount NUMERIC(12, 2) NOT NULL, 
	vat_rate NUMERIC(5, 2) NOT NULL, 
	vat_amount NUMERIC(12, 2) NOT NULL, 
	total_amount NUMERIC(12, 2) NOT NULL, 
	amount_paid NUMERIC(12, 2) NOT NULL, 
	change_due NUMERIC(12, 2) NOT NULL, 
	notes TEXT, 
	email_status VARCHAR(30), 
	email_sent_at DATETIME, 
	void_reason VARCHAR(255), 
	voided_by VARCHAR(120), 
	voided_at DATETIME, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	FOREIGN KEY(location_id) REFERENCES locations (id), 
	FOREIGN KEY(cashier_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE UNIQUE INDEX ix_sales_invoice_number ON sales (invoice_number);
CREATE INDEX ix_sales_location_id ON sales (location_id);
CREATE INDEX ix_sales_status ON sales (status);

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
	is_read BOOL NOT NULL, 
	is_active BOOL NOT NULL, 
	resolved_at DATETIME, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_alert_product_location_type UNIQUE (product_id, location_id, alert_type), 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE, 
	FOREIGN KEY(location_id) REFERENCES locations (id) ON DELETE CASCADE
);
CREATE INDEX ix_alerts_alert_type ON alerts (alert_type);
CREATE INDEX ix_alerts_is_active ON alerts (is_active);
CREATE INDEX ix_alerts_location_id ON alerts (location_id);
CREATE INDEX ix_alerts_product_id ON alerts (product_id);

CREATE TABLE goods_receipts (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	receipt_number VARCHAR(20) NOT NULL, 
	order_id INTEGER NOT NULL, 
	received_by VARCHAR(80), 
	received_at DATETIME NOT NULL, 
	delivery_note VARCHAR(120), 
	notes TEXT, 
	on_time BOOL NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (receipt_number), 
	FOREIGN KEY(order_id) REFERENCES purchase_orders (id) ON DELETE CASCADE
);
CREATE INDEX ix_goods_receipts_order_id ON goods_receipts (order_id);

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

CREATE TABLE purchase_order_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	unit_price NUMERIC(12, 2) NOT NULL, 
	received_quantity INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES purchase_orders (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
CREATE INDEX ix_purchase_order_items_order_id ON purchase_order_items (order_id);
CREATE INDEX ix_purchase_order_items_product_id ON purchase_order_items (product_id);

CREATE TABLE sale_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	sale_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	product_name VARCHAR(120) NOT NULL, 
	sku VARCHAR(40) NOT NULL, 
	unit_symbol VARCHAR(16), 
	quantity INTEGER NOT NULL, 
	unit_price NUMERIC(12, 2) NOT NULL, 
	cost_price NUMERIC(12, 2) NOT NULL, 
	line_discount NUMERIC(12, 2) NOT NULL, 
	line_total NUMERIC(12, 2) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(sale_id) REFERENCES sales (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
CREATE INDEX ix_sale_items_product_id ON sale_items (product_id);
CREATE INDEX ix_sale_items_sale_id ON sale_items (sale_id);

CREATE TABLE sale_returns (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	return_number VARCHAR(24) NOT NULL, 
	sale_id INTEGER NOT NULL, 
	location_id INTEGER NOT NULL, 
	processed_by_user_id INTEGER, 
	processed_by_name VARCHAR(120) NOT NULL, 
	refund_method VARCHAR(20) NOT NULL, 
	refund_amount NUMERIC(12, 2) NOT NULL, 
	reason VARCHAR(255) NOT NULL, 
	notes TEXT, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	FOREIGN KEY(sale_id) REFERENCES sales (id), 
	FOREIGN KEY(location_id) REFERENCES locations (id), 
	FOREIGN KEY(processed_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_sale_returns_location_id ON sale_returns (location_id);
CREATE UNIQUE INDEX ix_sale_returns_return_number ON sale_returns (return_number);
CREATE INDEX ix_sale_returns_sale_id ON sale_returns (sale_id);

CREATE TABLE sale_return_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	return_id INTEGER NOT NULL, 
	sale_item_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	product_name VARCHAR(120) NOT NULL, 
	sku VARCHAR(40) NOT NULL, 
	unit_symbol VARCHAR(16), 
	quantity INTEGER NOT NULL, 
	line_refund NUMERIC(12, 2) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(return_id) REFERENCES sale_returns (id) ON DELETE CASCADE, 
	FOREIGN KEY(sale_item_id) REFERENCES sale_items (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
CREATE INDEX ix_sale_return_items_product_id ON sale_return_items (product_id);
CREATE INDEX ix_sale_return_items_return_id ON sale_return_items (return_id);
CREATE INDEX ix_sale_return_items_sale_item_id ON sale_return_items (sale_item_id);

CREATE TABLE sale_payments (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	sale_id INTEGER NOT NULL, 
	method VARCHAR(20) NOT NULL, 
	amount NUMERIC(12, 2) NOT NULL, 
	reference VARCHAR(80), 
	PRIMARY KEY (id), 
	FOREIGN KEY(sale_id) REFERENCES sales (id) ON DELETE CASCADE
);
CREATE INDEX ix_sale_payments_sale_id ON sale_payments (sale_id);

CREATE TABLE stock_batches (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	product_id INTEGER NOT NULL, 
	location_id INTEGER NOT NULL, 
	batch_number VARCHAR(40) NOT NULL, 
	quantity INTEGER NOT NULL, 
	expiry_date DATE NOT NULL, 
	received_on DATE, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_batch_product_location_number UNIQUE (product_id, location_id, batch_number), 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE, 
	FOREIGN KEY(location_id) REFERENCES locations (id) ON DELETE CASCADE
);
CREATE INDEX ix_stock_batches_location_id ON stock_batches (location_id);
CREATE INDEX ix_stock_batches_product_id ON stock_batches (product_id);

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

CREATE TABLE stock_thresholds (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	location_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	min_quantity INTEGER NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_threshold_location_product UNIQUE (location_id, product_id), 
	FOREIGN KEY(location_id) REFERENCES locations (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
);
CREATE INDEX ix_stock_thresholds_location_id ON stock_thresholds (location_id);
CREATE INDEX ix_stock_thresholds_product_id ON stock_thresholds (product_id);

CREATE TABLE supplier_products (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	supplier_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	supplier_price NUMERIC(12, 2), 
	lead_time_days INTEGER, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_supplier_product UNIQUE (supplier_id, product_id), 
	FOREIGN KEY(supplier_id) REFERENCES suppliers (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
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

CREATE TABLE goods_receipt_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	receipt_id INTEGER NOT NULL, 
	order_item_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(receipt_id) REFERENCES goods_receipts (id) ON DELETE CASCADE, 
	FOREIGN KEY(order_item_id) REFERENCES purchase_order_items (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
CREATE INDEX ix_goods_receipt_items_order_item_id ON goods_receipt_items (order_item_id);
CREATE INDEX ix_goods_receipt_items_product_id ON goods_receipt_items (product_id);
CREATE INDEX ix_goods_receipt_items_receipt_id ON goods_receipt_items (receipt_id);

CREATE TABLE shipments (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	shipment_number VARCHAR(20) NOT NULL, 
	origin_location_id INTEGER, 
	origin_supplier VARCHAR(100), 
	destination_location_id INTEGER NOT NULL, 
	weight_kg INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	vehicle_id INTEGER, 
	driver_id INTEGER, 
	delivery_date DATE, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (shipment_number), 
	FOREIGN KEY(origin_location_id) REFERENCES locations (id), 
	FOREIGN KEY(destination_location_id) REFERENCES locations (id), 
	FOREIGN KEY(vehicle_id) REFERENCES vehicles (id), 
	FOREIGN KEY(driver_id) REFERENCES drivers (id)
);

CREATE TABLE restock_orders (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_number VARCHAR(20) NOT NULL, 
	shop_name VARCHAR(100) NOT NULL, 
	requested_by VARCHAR(80) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	notes TEXT, 
	location_id INTEGER, 
	source_location_id INTEGER, 
	shipment_id INTEGER, 
	expected_date DATE, 
	approved_by VARCHAR(80), 
	approved_at DATETIME, 
	dispatched_by VARCHAR(80), 
	dispatched_at DATETIME, 
	received_by VARCHAR(80), 
	received_at DATETIME, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (order_number), 
	FOREIGN KEY(location_id) REFERENCES locations (id) ON DELETE SET NULL, 
	FOREIGN KEY(source_location_id) REFERENCES locations (id) ON DELETE SET NULL, 
	FOREIGN KEY(shipment_id) REFERENCES shipments (id) ON DELETE SET NULL
);
CREATE INDEX ix_restock_orders_location_id ON restock_orders (location_id);
CREATE INDEX ix_restock_orders_shipment_id ON restock_orders (shipment_id);
CREATE INDEX ix_restock_orders_source_location_id ON restock_orders (source_location_id);

CREATE TABLE shipment_events (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	shipment_id INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	FOREIGN KEY(shipment_id) REFERENCES shipments (id) ON DELETE CASCADE
);

CREATE TABLE shipment_notifications (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	shipment_id INTEGER NOT NULL, 
	location_id INTEGER NOT NULL, 
	message VARCHAR(255) NOT NULL, 
	is_read BOOL NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	FOREIGN KEY(shipment_id) REFERENCES shipments (id) ON DELETE CASCADE, 
	FOREIGN KEY(location_id) REFERENCES locations (id)
);
CREATE INDEX ix_shipment_notifications_location_id ON shipment_notifications (location_id);
CREATE INDEX ix_shipment_notifications_shipment_id ON shipment_notifications (shipment_id);

CREATE TABLE restock_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	approved_quantity INTEGER, 
	dispatched_quantity INTEGER NOT NULL DEFAULT 0, 
	received_quantity INTEGER NOT NULL DEFAULT 0, 
	note VARCHAR(255), 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES restock_orders (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
CREATE INDEX ix_restock_items_product_id ON restock_items (product_id);

CREATE TABLE stock_transfers (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	transfer_number VARCHAR(20) NOT NULL, 
	source_location_id INTEGER NOT NULL, 
	destination_location_id INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	notes TEXT, 
	sent_by VARCHAR(80), 
	sent_at DATETIME NOT NULL, 
	received_by VARCHAR(80), 
	received_at DATETIME, 
	cancelled_by VARCHAR(80), 
	cancelled_at DATETIME, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	UNIQUE (transfer_number), 
	FOREIGN KEY(source_location_id) REFERENCES locations (id), 
	FOREIGN KEY(destination_location_id) REFERENCES locations (id)
);
CREATE INDEX ix_stock_transfers_destination_location_id ON stock_transfers (destination_location_id);
CREATE INDEX ix_stock_transfers_source_location_id ON stock_transfers (source_location_id);
CREATE INDEX ix_stock_transfers_status ON stock_transfers (status);

CREATE TABLE stock_transfer_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	transfer_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	received_quantity INTEGER NOT NULL DEFAULT 0, 
	returned_quantity INTEGER NOT NULL DEFAULT 0, 
	note VARCHAR(255), 
	PRIMARY KEY (id), 
	FOREIGN KEY(transfer_id) REFERENCES stock_transfers (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
CREATE INDEX ix_stock_transfer_items_product_id ON stock_transfer_items (product_id);
CREATE INDEX ix_stock_transfer_items_transfer_id ON stock_transfer_items (transfer_id);

-- Default stock locations (a stock count is always taken at one location).
INSERT IGNORE INTO locations (name, kind, is_primary, is_active) VALUES
  ('Main Warehouse', 'WAREHOUSE', 1, 1),
  ('StockWise Dhanmondi Branch', 'SHOP', 0, 1),
  ('StockWise Uttara Branch', 'SHOP', 0, 1);
