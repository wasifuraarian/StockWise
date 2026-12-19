"""All SQLAlchemy models of StockWise (imported for metadata discovery)."""

from app.models.alert import Alert
from app.models.catalog import Brand, Category, Unit
from app.models.fleet import Driver, Vehicle
from app.models.product import Product
from app.models.restock import RestockItem, RestockOrder
from app.models.stock import StockCount
from app.models.user import User

from app.models.purchase_order import (
    GoodsReceipt,
    GoodsReceiptItem,
    PurchaseOrder,
    PurchaseOrderItem,
)

__all__ = [
    "Alert",
    "Brand",
    "Category",
    "Unit",
    "Product",
    "StockCount",
    "User",
    "Driver",
    "Vehicle",
    "RestockOrder",
    "RestockItem",
    "PurchaseOrder",
    "PurchaseOrderItem",
    "GoodsReceipt",
    "GoodsReceiptItem",
]
