-- StockWise: Shipment Tracking, Delivery Planning and driver logins (Mehedi Hasan Somoy)
-- Run once against the stockwise database, then restart the backend.
-- NOTE: this REBUILDS the three shipment tables, so any test shipments are deleted.
--       Vehicles, drivers and every other table are left untouched.

USE stockwise;

-- 1. A driver profile can be linked to one DRIVER sign-in account.
ALTER TABLE drivers
    ADD COLUMN user_id INTEGER NULL,
    ADD CONSTRAINT uq_driver_user UNIQUE (user_id),
    ADD CONSTRAINT fk_driver_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL;

-- 2. Shipments now point at real warehouse/shop rows in `locations`.
DROP TABLE IF EXISTS shipment_notifications;
DROP TABLE IF EXISTS shipment_events;
DROP TABLE IF EXISTS shipments;

CREATE TABLE shipments (
    id INTEGER NOT NULL AUTO_INCREMENT,
    shipment_number VARCHAR(20) NOT NULL,
    origin_location_id INTEGER NULL,
    origin_supplier VARCHAR(100) NULL,
    destination_location_id INTEGER NOT NULL,
    weight_kg INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    vehicle_id INTEGER NULL,
    driver_id INTEGER NULL,
    delivery_date DATE NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE (shipment_number),
    FOREIGN KEY (origin_location_id) REFERENCES locations (id),
    FOREIGN KEY (destination_location_id) REFERENCES locations (id),
    FOREIGN KEY (vehicle_id) REFERENCES vehicles (id),
    FOREIGN KEY (driver_id) REFERENCES drivers (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE shipment_events (
    id INTEGER NOT NULL AUTO_INCREMENT,
    shipment_id INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    FOREIGN KEY (shipment_id) REFERENCES shipments (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE shipment_notifications (
    id INTEGER NOT NULL AUTO_INCREMENT,
    shipment_id INTEGER NOT NULL,
    location_id INTEGER NOT NULL,
    message VARCHAR(255) NOT NULL,
    is_read BOOL NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX ix_shipment_notifications_shipment_id (shipment_id),
    INDEX ix_shipment_notifications_location_id (location_id),
    FOREIGN KEY (shipment_id) REFERENCES shipments (id) ON DELETE CASCADE,
    FOREIGN KEY (location_id) REFERENCES locations (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
