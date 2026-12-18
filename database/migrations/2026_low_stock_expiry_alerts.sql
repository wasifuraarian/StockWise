-- StockWise: Low Stock & Expiry Alerts
-- Safe additive migration for an existing StockWise database.
-- Run once against the stockwise database; it does not modify existing records.

USE stockwise;

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER NOT NULL AUTO_INCREMENT,
    product_id INTEGER NOT NULL,
    location_id INTEGER NOT NULL,
    alert_type VARCHAR(30) NOT NULL,
    severity VARCHAR(15) NOT NULL,
    title VARCHAR(120) NOT NULL,
    message TEXT NOT NULL,
    current_quantity INTEGER NULL,
    threshold_quantity INTEGER NULL,
    expiry_date DATE NULL,
    days_remaining INTEGER NULL,
    is_read BOOL NOT NULL DEFAULT 0,
    is_active BOOL NOT NULL DEFAULT 1,
    resolved_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    CONSTRAINT uq_alert_product_location_type UNIQUE (product_id, location_id, alert_type),
    CONSTRAINT fk_alert_product FOREIGN KEY (product_id)
        REFERENCES products (id) ON DELETE CASCADE,
    CONSTRAINT fk_alert_location FOREIGN KEY (location_id)
        REFERENCES locations (id) ON DELETE CASCADE,
    INDEX ix_alerts_product_id (product_id),
    INDEX ix_alerts_location_id (location_id),
    INDEX ix_alerts_alert_type (alert_type),
    INDEX ix_alerts_is_active (is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
