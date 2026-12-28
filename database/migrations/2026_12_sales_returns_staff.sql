-- Features 4 and 5: sales returns + shop/staff management.
-- Only for an EXISTING database. The easy way is:  python -m app.database.migrate
-- (it does the same thing and skips anything already done).
-- New tables (sale_returns, sale_return_items) are created by the app at startup.

ALTER TABLE locations ADD COLUMN address VARCHAR(255) NULL;
ALTER TABLE locations ADD COLUMN phone VARCHAR(30) NULL;
ALTER TABLE users ADD COLUMN phone VARCHAR(30) NULL;
ALTER TABLE users ADD COLUMN location_id INTEGER NULL;
CREATE INDEX ix_users_location_id ON users (location_id);
ALTER TABLE users ADD CONSTRAINT fk_users_location FOREIGN KEY (location_id) REFERENCES locations (id) ON DELETE SET NULL;
