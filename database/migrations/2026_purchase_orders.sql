-- Feature 12: Purchase Orders & Goods Receiving
USE stockwise;

CREATE TABLE IF NOT EXISTS purchase_orders (
	id INTEGER NOT NULL AUTO_INCREMENT,
	po_number VARCHAR(20) NOT NULL,
	supplier_id INTEGER NOT NULL,
	location_id INTEGER,
	status VARCHAR(20) NOT NULL,
	order_date DATE NOT NULL,
	expected_date DATE,
	notes TEXT,
	created_by VARCHAR(80) NOT NULL,
	sent_by VARCHAR(80),
	sent_at DATETIME,
	completed_at DATETIME,
	created_at DATETIME NOT NULL DEFAULT (now()),
	updated_at DATETIME NOT NULL DEFAULT (now()),
	PRIMARY KEY (id),
	UNIQUE (po_number),
	FOREIGN KEY(supplier_id) REFERENCES suppliers (id),
	FOREIGN KEY(location_id) REFERENCES locations (id) ON DELETE SET NULL
);
CREATE INDEX ix_purchase_orders_supplier_id ON purchase_orders (supplier_id);
CREATE INDEX ix_purchase_orders_location_id ON purchase_orders (location_id);

CREATE TABLE IF NOT EXISTS purchase_order_items (
	id INTEGER NOT NULL AUTO_INCREMENT,
	purchase_order_id INTEGER NOT NULL,
	product_id INTEGER NOT NULL,
	quantity INTEGER NOT NULL,
	unit_price NUMERIC(12, 2) NOT NULL,
	received_quantity INTEGER NOT NULL DEFAULT 0,
	PRIMARY KEY (id),
	CONSTRAINT uq_po_item_product UNIQUE (purchase_order_id, product_id),
	FOREIGN KEY(purchase_order_id) REFERENCES purchase_orders (id) ON DELETE CASCADE,
	FOREIGN KEY(product_id) REFERENCES products (id)
);
CREATE INDEX ix_purchase_order_items_product_id ON purchase_order_items (product_id);

CREATE TABLE IF NOT EXISTS purchase_order_receipts (
	id INTEGER NOT NULL AUTO_INCREMENT,
	receipt_number VARCHAR(20) NOT NULL,
	purchase_order_id INTEGER NOT NULL,
	received_by VARCHAR(80) NOT NULL,
	note VARCHAR(255),
	created_at DATETIME NOT NULL DEFAULT (now()),
	updated_at DATETIME NOT NULL DEFAULT (now()),
	PRIMARY KEY (id),
	UNIQUE (receipt_number),
	FOREIGN KEY(purchase_order_id) REFERENCES purchase_orders (id) ON DELETE CASCADE
);
CREATE INDEX ix_purchase_order_receipts_purchase_order_id ON purchase_order_receipts (purchase_order_id);

CREATE TABLE IF NOT EXISTS purchase_order_receipt_items (
	id INTEGER NOT NULL AUTO_INCREMENT,
	receipt_id INTEGER NOT NULL,
	item_id INTEGER NOT NULL,
	quantity INTEGER NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(receipt_id) REFERENCES purchase_order_receipts (id) ON DELETE CASCADE,
	FOREIGN KEY(item_id) REFERENCES purchase_order_items (id) ON DELETE CASCADE
);
