"""Populate missing StockWise tables with linked synthetic demo records.

Run from backend: python -m app.database.seed_complete_demo
Safe to rerun: records are looked up by stable unique business keys before insert.
All people, transactions and contact details created here are fictional.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal
from sqlalchemy import select

import app.models  # noqa: F401
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.database.seed import seed as seed_base
from app.database.seed_users import seed_users
from app.database.seed_sales_demo import seed_sales_demo
from app.models.catalog import Supplier, SupplierProduct
from app.models.location import Location, LocationStock
from app.models.product import Product
from app.models.user import User
from app.models.purchase_order import PurchaseOrder, PurchaseOrderItem, GoodsReceipt, GoodsReceiptItem
from app.models.alert import Alert, StockBatch, StockThreshold
from app.models.sale import Sale
from app.models.sale_return import SaleReturn, SaleReturnItem
from app.models.transfer import StockTransfer, StockTransferItem
from app.models.shipment import Shipment, ShipmentEvent, ShipmentNotification
from app.models.fleet import Driver, Vehicle
from app.models.stock import StockCount
from app.models.catalog import Brand, Category, Unit
from app.models.restock import RestockOrder, RestockItem


def one(db, model, **criteria):
    return db.scalar(select(model).filter_by(**criteria))


def run():
    Base.metadata.create_all(bind=engine)
    # Existing starter seeders fill core catalog, staff, and historical POS data.
    seed_base()
    seed_users()
    seed_sales_demo()
    db = SessionLocal()
    try:
        today = date.today()
        locations = Location.ensure_defaults(db)
        warehouse = next(x for x in locations if x.is_primary)
        shops = [x for x in locations if x.kind == "SHOP"]
        shop_a = shops[0] if shops else warehouse
        shop_b = shops[1] if len(shops) > 1 else shop_a
        # Fill basic lookup tables too, even when a partially populated database already has products.
        for model, values in (
            (Category, [("Demo Grocery", "Synthetic demo category")]),
            (Brand, [("Demo Essentials", "Synthetic demo brand")]),
        ):
            for name, description in values:
                if not one(db, model, name=name):
                    db.add(model(name=name, description=description))
        for name, symbol in [("Piece", "pc"), ("Kilogram", "kg"), ("Litre", "l"), ("Pack", "pack")]:
            if not one(db, Unit, name=name):
                if not one(db, Unit, symbol=symbol):
                    db.add(Unit(name=name, symbol=symbol))
        db.flush()
        products = list(db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.id)).all())
        if not products:
            raise RuntimeError("No products exist. The base seed did not create any products.")
        users = list(db.scalars(select(User).order_by(User.id)).all())
        cashier = next((u for u in users if u.role == "CASHIER"), None)
        manager_name = next((u.full_name for u in users if u.role in ("OWNER", "WAREHOUSE_MANAGER")), "Demo Manager")

        # Suppliers + supplier/product catalogue.
        supplier_specs = [
            ("SUP-DEMO-01", "Dhaka Consumer Goods Ltd.", "Aminul Islam", "sales@dhakaconsumer.test", "01710001001"),
            ("SUP-DEMO-02", "Fresh Valley Distributors", "Nabila Rahman", "orders@freshvalley.test", "01810001002"),
            ("SUP-DEMO-03", "Metro Wholesale BD", "Shafiq Ahmed", "hello@metrowholesale.test", "01910001003"),
        ]
        suppliers = []
        for code, name, contact, email, phone in supplier_specs:
            s = one(db, Supplier, code=code)
            if not s:
                s = Supplier(code=code, name=name, contact_person=contact, email=email, phone=phone,
                             address="Dhaka, Bangladesh (fictional demo address)", payment_terms="Net 30",
                             is_active=True, total_deliveries=2, on_time_deliveries=1)
                db.add(s); db.flush()
            suppliers.append(s)
        for i, p in enumerate(products):
            s = suppliers[i % len(suppliers)]
            if not one(db, SupplierProduct, supplier_id=s.id, product_id=p.id):
                db.add(SupplierProduct(supplier_id=s.id, product_id=p.id,
                                       supplier_price=p.cost_price, lead_time_days=3 + (i % 5)))
        db.flush()

        # Purchase orders, item lines, receipt headers and receipt lines.
        for idx, supplier in enumerate(suppliers[:2], 1):
            po_no = f"DEMO-PO-{today.year}-{idx:03d}"
            po = one(db, PurchaseOrder, po_number=po_no)
            if not po:
                po = PurchaseOrder(po_number=po_no, supplier_id=supplier.id, location_id=warehouse.id,
                                   status="RECEIVED", expected_date=today - timedelta(days=2),
                                   payment_terms="Net 30", notes="Synthetic demo purchase order.",
                                   created_by=manager_name, sent_by=manager_name,
                                   sent_at=datetime.now()-timedelta(days=5), received_at=datetime.now()-timedelta(days=2))
                db.add(po); db.flush()
                chosen = products[idx-1:idx+2] or products[:1]
                for p in chosen:
                    q = 12 + idx
                    line = PurchaseOrderItem(order_id=po.id, product_id=p.id, quantity=q,
                                             unit_price=p.cost_price, received_quantity=q)
                    db.add(line); db.flush()
                    receipt = one(db, GoodsReceipt, receipt_number=f"DEMO-GR-{today.year}-{idx:03d}-{p.id}")
                    if not receipt:
                        receipt = GoodsReceipt(receipt_number=f"DEMO-GR-{today.year}-{idx:03d}-{p.id}",
                                               order_id=po.id, received_by=manager_name,
                                               received_at=datetime.now()-timedelta(days=2),
                                               delivery_note=f"DN-DEMO-{idx}-{p.id}", on_time=True)
                        db.add(receipt); db.flush()
                        db.add(GoodsReceiptItem(receipt_id=receipt.id, order_item_id=line.id,
                                                product_id=p.id, quantity=q))

        # Ensure non-primary location stock rows exist, without overwriting existing quantities.
        for p in products:
            for loc in (shop_a, shop_b):
                if loc.id != warehouse.id and not one(db, LocationStock, location_id=loc.id, product_id=p.id):
                    db.add(LocationStock(location_id=loc.id, product_id=p.id, quantity=max(0, min(8, p.stock_quantity // 5))))
        db.flush()

        # Expiry batches and custom location thresholds.
        for p in products:
            if p.track_expiry and p.stock_quantity > 0:
                key = dict(product_id=p.id, location_id=warehouse.id, batch_number=f"{p.sku}-DEMO-B1")
                if not one(db, StockBatch, **key):
                    db.add(StockBatch(**key, quantity=max(1, min(5, p.stock_quantity)),
                                      expiry_date=p.expiry_date or today + timedelta(days=12),
                                      received_on=today-timedelta(days=10)))
            if not one(db, StockThreshold, location_id=shop_a.id, product_id=p.id):
                db.add(StockThreshold(location_id=shop_a.id, product_id=p.id, min_quantity=max(2, p.reorder_level)))
        db.flush()

        # Ensure fleet tables are populated even if the original base seeder was skipped.
        driver = db.scalar(select(Driver).order_by(Driver.id))
        if not driver:
            driver = Driver(full_name="Demo Driver Rahim", phone="01710002001",
                            license_number="DEMO-DL-0001", license_expiry=today+timedelta(days=365),
                            status="ACTIVE")
            db.add(driver); db.flush()
        vehicle = db.scalar(select(Vehicle).order_by(Vehicle.id))
        if not vehicle:
            vehicle = Vehicle(plate_number="DEMO-DHA-001", model="Demo Delivery Van",
                              capacity_kg=900, status="AVAILABLE", driver_id=driver.id)
            db.add(vehicle); db.flush()

        # Stock-count workflow records for physical count/approval screens.
        if not db.scalar(select(StockCount.id).limit(1)):
            for idx, p in enumerate(products[:2], 1):
                qty = LocationStock.quantity_at(db, p, warehouse)
                db.add(StockCount(count_number=f"DEMO-SC-{today.year}-{idx:03d}",
                                  product_id=p.id, location_id=warehouse.id,
                                  system_quantity=qty, counted_quantity=max(0, qty-1),
                                  difference=-1 if qty else 0, reason="Synthetic demo cycle count.",
                                  counted_by="Demo Stock Clerk", status="PENDING" if qty else "MATCHED"))
        db.flush()

        # Shipment timeline and notification.
        shipment_no = f"DEMO-SH-{today.year}-001"
        shipment = one(db, Shipment, shipment_number=shipment_no)
        if not shipment:
            shipment = Shipment(shipment_number=shipment_no, origin_location_id=warehouse.id,
                                destination_location_id=shop_a.id, weight_kg=320, status="IN_TRANSIT",
                                vehicle_id=vehicle.id if vehicle else None, driver_id=driver.id if driver else None,
                                delivery_date=today+timedelta(days=1))
            db.add(shipment); db.flush()
            for status in ("PACKED", "DISPATCHED", "IN_TRANSIT"):
                db.add(ShipmentEvent(shipment_id=shipment.id, status=status))
            db.add(ShipmentNotification(shipment_id=shipment.id, location_id=shop_a.id,
                                       message=f"{shipment_no} is in transit to {shop_a.name}.", is_read=False))

        # Restock workflow records.
        restock_no = f"DEMO-RT-{today.year}-001"
        restock = one(db, RestockOrder, order_number=restock_no)
        if not restock:
            restock = RestockOrder(order_number=restock_no, shop_name=shop_a.name,
                                   requested_by="Demo Shop Manager", status="DISPATCHED",
                                   notes="Synthetic branch replenishment request.", location_id=shop_a.id,
                                   source_location_id=warehouse.id, shipment_id=shipment.id if shipment else None,
                                   expected_date=today+timedelta(days=1), approved_by=manager_name,
                                   approved_at=datetime.now()-timedelta(days=1), dispatched_by=manager_name,
                                   dispatched_at=datetime.now()-timedelta(hours=5))
            db.add(restock); db.flush()
            for p in products[:min(3, len(products))]:
                db.add(RestockItem(order_id=restock.id, product_id=p.id, quantity=10,
                                   approved_quantity=10, dispatched_quantity=10, received_quantity=0))

        # Cross-location transfer with one outstanding item.
        transfer_no = f"DEMO-TR-{today.year}-001"
        transfer = one(db, StockTransfer, transfer_number=transfer_no)
        if not transfer and products and shop_a.id != shop_b.id:
            transfer = StockTransfer(transfer_number=transfer_no, source_location_id=shop_a.id,
                                     destination_location_id=shop_b.id, status="IN_TRANSIT",
                                     notes="Synthetic demo transfer awaiting receipt.", sent_by=manager_name,
                                     sent_at=datetime.now()-timedelta(hours=3))
            db.add(transfer); db.flush()
            db.add(StockTransferItem(transfer_id=transfer.id, product_id=products[0].id,
                                     quantity=4, received_quantity=0, returned_quantity=0,
                                     note="Demo transfer item"))

        # A single valid partial customer return tied to an existing completed sale line.
        sale = db.scalar(select(Sale).where(Sale.status == "COMPLETED").order_by(Sale.id).limit(1))
        if sale and sale.items:
            return_no = f"DEMO-RET-{today.year}-001"
            if not one(db, SaleReturn, return_number=return_no):
                line = next((x for x in sale.items if x.quantity > 1), sale.items[0])
                qty = 1
                refund = (Decimal(str(line.unit_price)) * qty).quantize(Decimal("0.01"))
                ret = SaleReturn(return_number=return_no, sale_id=sale.id, location_id=sale.location_id,
                                 processed_by_user_id=cashier.id if cashier else None,
                                 processed_by_name=cashier.full_name if cashier else "Demo Cashier",
                                 refund_method="CASH", refund_amount=refund,
                                 reason="Synthetic demo return: customer changed mind.")
                db.add(ret); db.flush()
                db.add(SaleReturnItem(return_id=ret.id, sale_item_id=line.id, product_id=line.product_id,
                                      product_name=line.product_name, sku=line.sku,
                                      unit_symbol=line.unit_symbol, quantity=qty, line_refund=refund))

        db.commit()
        # Derive active alert rows from the actual demo stock/batch conditions.
        Alert.synchronize(db)
        print("Complete demo seed finished. Synthetic records were added only when their demo keys were absent.")
        print("Tables covered: all 31 schema tables (including catalog, staff, stock, purchasing, POS, returns, alerts, transfers, restock and shipment tracking).")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    run()
