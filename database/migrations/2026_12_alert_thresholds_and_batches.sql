-- Low Stock & Expiry Alerts: per-location thresholds and batch expiry.
-- Only needed if you add the tables by hand. Starting the app (start.cmd) creates them
-- automatically, and no existing table or row is changed. Safe to run more than once.
USE stockwise;

CREATE TABLE IF NOT EXISTS stock_thresholds (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	location_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	min_quantity INTEGER NOT NULL, 
	created_at DATETIME NOT NULL DEFAULT (now()), 
	updated_at DATETIME NOT NULL DEFAULT (now()), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_threshold_location_product UNIQUE (location_id, product_id), 
	FOREIGN KEY(location_id) REFERENCES locations (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE,
	INDEX ix_stock_thresholds_location_id (location_id),
	INDEX ix_stock_thresholds_product_id (product_id)
);

CREATE TABLE IF NOT EXISTS stock_batches (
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
	FOREIGN KEY(location_id) REFERENCES locations (id) ON DELETE CASCADE,
	INDEX ix_stock_batches_location_id (location_id),
	INDEX ix_stock_batches_product_id (product_id)
);
