-- StockWise Migration: POS Billing, Upgraded Shop Restock Orders & Demand Forecast
-- Compatible with MySQL 8.0 and MariaDB 10.4+ (XAMPP phpMyAdmin).
-- Tip: You can also run `python -m app.database.migrate` from `backend/` for an
-- automatic, idempotent Python migration.

-- ---------------------------------------------------------------------------
-- 1. POS Billing tables
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sales (
    id INT AUTO_INCREMENT PRIMARY KEY,
    invoice_number VARCHAR(24) NOT NULL UNIQUE,
    location_id INT NOT NULL,
    cashier_user_id INT NULL,
    cashier_name VARCHAR(120) NOT NULL,
    customer_name VARCHAR(120) NULL,
    customer_phone VARCHAR(30) NULL,
    customer_email VARCHAR(255) NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'COMPLETED',
    subtotal DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    discount_type VARCHAR(15) NOT NULL DEFAULT 'NONE',
    discount_value DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    discount_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    taxable_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    vat_rate DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
    vat_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    total_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    amount_paid DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    change_due DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    notes TEXT NULL,
    email_status VARCHAR(30) NULL,
    email_sent_at DATETIME NULL,
    void_reason VARCHAR(255) NULL,
    voided_by VARCHAR(120) NULL,
    voided_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_sales_location_id (location_id),
    INDEX ix_sales_status (status),
    INDEX ix_sales_created_at (created_at),
    CONSTRAINT fk_sales_location FOREIGN KEY (location_id) REFERENCES locations(id),
    CONSTRAINT fk_sales_cashier FOREIGN KEY (cashier_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS sale_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sale_id INT NOT NULL,
    product_id INT NOT NULL,
    product_name VARCHAR(120) NOT NULL,
    sku VARCHAR(40) NOT NULL,
    unit_symbol VARCHAR(16) NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    cost_price DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    line_discount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    line_total DECIMAL(12, 2) NOT NULL,
    INDEX ix_sale_items_sale_id (sale_id),
    INDEX ix_sale_items_product_id (product_id),
    CONSTRAINT fk_sale_items_sale FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE,
    CONSTRAINT fk_sale_items_product FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS sale_payments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sale_id INT NOT NULL,
    method VARCHAR(20) NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    reference VARCHAR(80) NULL,
    INDEX ix_sale_payments_sale_id (sale_id),
    CONSTRAINT fk_sale_payments_sale FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------------
-- 2. Upgrade restock_orders & restock_items (idempotent via INFORMATION_SCHEMA)
-- ---------------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sw_add_column_if_missing;
DELIMITER $$
CREATE PROCEDURE sw_add_column_if_missing(
    IN p_table VARCHAR(64),
    IN p_column VARCHAR(64),
    IN p_definition TEXT
)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = p_table
          AND COLUMN_NAME = p_column
    ) THEN
        SET @ddl = CONCAT('ALTER TABLE `', p_table, '` ADD COLUMN `', p_column, '` ', p_definition);
        PREPARE stmt FROM @ddl;
        EXECUTE stmt;
        DEALLOCATE PREPARE stmt;
    END IF;
END$$

CREATE PROCEDURE sw_add_fk_if_missing(
    IN p_table VARCHAR(64),
    IN p_constraint VARCHAR(64),
    IN p_column VARCHAR(64),
    IN p_ref VARCHAR(128),
    IN p_on_delete VARCHAR(20)
)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = DATABASE()
          AND TABLE_NAME = p_table
          AND CONSTRAINT_NAME = p_constraint
    ) THEN
        SET @ddl = CONCAT(
            'ALTER TABLE `', p_table, '` ',
            'ADD INDEX `ix_', p_table, '_', p_column, '` (`', p_column, '`), ',
            'ADD CONSTRAINT `', p_constraint, '` FOREIGN KEY (`', p_column, '`) ',
            'REFERENCES ', p_ref, ' ON DELETE ', p_on_delete
        );
        PREPARE stmt FROM @ddl;
        EXECUTE stmt;
        DEALLOCATE PREPARE stmt;
    END IF;
END$$
DELIMITER ;

CALL sw_add_column_if_missing('restock_orders', 'location_id', 'INT NULL');
CALL sw_add_column_if_missing('restock_orders', 'source_location_id', 'INT NULL');
CALL sw_add_column_if_missing('restock_orders', 'shipment_id', 'INT NULL');
CALL sw_add_column_if_missing('restock_orders', 'expected_date', 'DATE NULL');
CALL sw_add_column_if_missing('restock_orders', 'approved_by', 'VARCHAR(80) NULL');
CALL sw_add_column_if_missing('restock_orders', 'approved_at', 'DATETIME NULL');
CALL sw_add_column_if_missing('restock_orders', 'dispatched_by', 'VARCHAR(80) NULL');
CALL sw_add_column_if_missing('restock_orders', 'dispatched_at', 'DATETIME NULL');
CALL sw_add_column_if_missing('restock_orders', 'received_by', 'VARCHAR(80) NULL');
CALL sw_add_column_if_missing('restock_orders', 'received_at', 'DATETIME NULL');

CALL sw_add_fk_if_missing('restock_orders', 'fk_restock_orders_location', 'location_id', 'locations(id)', 'SET NULL');
CALL sw_add_fk_if_missing('restock_orders', 'fk_restock_orders_source_location', 'source_location_id', 'locations(id)', 'SET NULL');
CALL sw_add_fk_if_missing('restock_orders', 'fk_restock_orders_shipment', 'shipment_id', 'shipments(id)', 'SET NULL');

CALL sw_add_column_if_missing('restock_items', 'approved_quantity', 'INT NULL');
CALL sw_add_column_if_missing('restock_items', 'dispatched_quantity', 'INT NOT NULL DEFAULT 0');
CALL sw_add_column_if_missing('restock_items', 'received_quantity', 'INT NOT NULL DEFAULT 0');

DROP PROCEDURE IF EXISTS sw_add_column_if_missing;
DROP PROCEDURE IF EXISTS sw_add_fk_if_missing;

-- The new statuses (DISPATCHED, PARTIALLY_RECEIVED) must fit the status column even if it was an ENUM.
ALTER TABLE restock_orders MODIFY `status` VARCHAR(20) NOT NULL DEFAULT 'PENDING';

-- Backfill legacy rows safely
UPDATE restock_orders ro
JOIN locations l ON LOWER(TRIM(ro.shop_name)) = LOWER(TRIM(l.name))
SET ro.location_id = l.id
WHERE ro.location_id IS NULL;

UPDATE restock_items ri
JOIN restock_orders ro ON ro.id = ri.order_id
SET ri.approved_quantity = ri.quantity
WHERE ri.approved_quantity IS NULL
  AND ro.status IN ('APPROVED', 'ORDERED', 'DISPATCHED', 'PARTIALLY_RECEIVED', 'RECEIVED');

UPDATE restock_items ri
JOIN restock_orders ro ON ro.id = ri.order_id
SET ri.received_quantity = ri.quantity
WHERE ri.received_quantity = 0
  AND ro.status = 'RECEIVED';
