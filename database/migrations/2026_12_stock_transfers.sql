-- Cross-location inventory & transfers: stock_transfers and stock_transfer_items.
-- Only needed if you add the tables by hand. Starting the app (start.cmd) creates them
-- automatically, and no existing table or row is changed. Safe to run more than once.
USE stockwise;

CREATE TABLE IF NOT EXISTS stock_transfers (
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
	FOREIGN KEY(destination_location_id) REFERENCES locations (id),
	INDEX ix_stock_transfers_destination_location_id (destination_location_id),
	INDEX ix_stock_transfers_source_location_id (source_location_id),
	INDEX ix_stock_transfers_status (status)
);

CREATE TABLE IF NOT EXISTS stock_transfer_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	transfer_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	received_quantity INTEGER NOT NULL DEFAULT 0, 
	returned_quantity INTEGER NOT NULL DEFAULT 0, 
	note VARCHAR(255), 
	PRIMARY KEY (id), 
	FOREIGN KEY(transfer_id) REFERENCES stock_transfers (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id),
	INDEX ix_stock_transfer_items_product_id (product_id),
	INDEX ix_stock_transfer_items_transfer_id (transfer_id)
);
