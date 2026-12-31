"""All SQLAlchemy models of StockWise (imported for metadata discovery)."""

from app.models.alert import Alert, StockBatch, StockThreshold
from app.models.catalog import Brand, Category, Unit
from app.models.fleet import Driver, Vehicle
from app.models.location import Location, LocationStock
from app.models.product import Product
from app.models.restock import RestockItem, RestockOrder
from app.models.sale import Sale, SaleItem, SalePayment
from app.models.sale_return import SaleReturn, SaleReturnItem
from app.models.shipment import Shipment, ShipmentEvent, ShipmentNotification
from app.models.stock import StockCount
from app.models.transfer import StockTransfer, StockTransferItem
from app.models.user import User

__all__ = [
    "Alert",
    "StockBatch",
    "StockThreshold",
    "Brand",
    "Category",
    "Unit",
    "Location",
    "LocationStock",
    "Product",
    "StockCount",
    "StockTransfer",
    "StockTransferItem",
    "User",
    "Driver",
    "Vehicle",
    "Shipment",
    "ShipmentEvent",
    "ShipmentNotification",
    "RestockOrder",
    "RestockItem",
    "Sale",
    "SaleItem",
    "SalePayment",
    "SaleReturn",
    "SaleReturnItem",
]

from app.models.batch_moves import BatchInTransit  # noqa: F401
