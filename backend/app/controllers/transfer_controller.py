"""Stock transfer controller (MVC: Controller).

Sending takes units out of the source location at once; they stay "in transit" until the
receiving location confirms them. Everything is planned and validated before any stock
moves, so a failed request never leaves half a transfer behind.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.permissions import ensure_own_location
from app.core.product_helpers import lock_products
from app.models.alert import Alert
from app.models.batch_moves import deliver_batches, send_batches
from app.models.location import Location, LocationStock
from app.models.product import Product
from app.models.transfer import (
    OPEN_TRANSFER_STATUSES,
    TRANSFER_STATUSES,
    StockTransfer,
    StockTransferItem,
)
from app.models.user import User
from app.schemas.transfer import TransferCreate, TransferReceive
from app.views.transfer_view import render_transfer, render_transfers


class TransferController:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Reads
    # ------------------------------------------------------------------ #
    def index(
        self,
        *,
        status: str | None = None,
        location_id: int | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        """GET /api/transfers"""
        if status:
            status = status.upper()
            if status != "OPEN" and status not in TRANSFER_STATUSES:
                raise ValidationError(
                    f"Status must be OPEN or one of: {', '.join(TRANSFER_STATUSES)}"
                )
        return render_transfers(
            StockTransfer.recent(
                self.db, status=status, location_id=location_id, search=search, limit=limit
            )
        )

    def show(self, transfer_id: int) -> dict:
        """GET /api/transfers/{id}"""
        return render_transfer(self._transfer(transfer_id))

    # ------------------------------------------------------------------ #
    # Send
    # ------------------------------------------------------------------ #
    def store(self, payload: TransferCreate, user: User | None = None) -> dict:
        """POST /api/transfers - send units from one location to another."""
        for _ in range(3):
            try:
                return self._store_once(payload, user)
            except IntegrityError:
                self.db.rollback()  # two people took the same transfer number: try again
        raise ConflictError("Could not create the transfer. Please try again.")

    def _store_once(self, payload: TransferCreate, user: User | None) -> dict:
        ensure_own_location(user, payload.source_location_id)
        source = self._location(payload.source_location_id)
        destination = self._location(payload.destination_location_id)
        if source.id == destination.id:
            raise ValidationError("The sending and receiving locations must be different.")

        product_ids = [entry.product_id for entry in payload.items]
        if len(set(product_ids)) != len(product_ids):
            raise ValidationError("The same product appears more than once. Merge the quantities.")

        lock_products(self.db, product_ids)
        planned: list[tuple[Product, int, str | None]] = []
        for entry in payload.items:
            product = Product.find(self.db, entry.product_id)
            if product is None:
                raise NotFoundError(f"Product #{entry.product_id} was not found.")
            if not product.is_active:
                raise ConflictError(f"Product '{product.name}' is inactive and cannot be transferred.")
            available = LocationStock.quantity_at(self.db, product, source)
            if available < entry.quantity:
                raise ConflictError(
                    f"Insufficient stock for '{product.name}' at {source.name}: "
                    f"available {available}, trying to send {entry.quantity}."
                )
            planned.append((product, entry.quantity, entry.note))

        transfer = StockTransfer(
            transfer_number=StockTransfer.next_number(self.db, StockTransfer.transfer_number, "TRF"),
            source_location_id=source.id,
            destination_location_id=destination.id,
            status="IN_TRANSIT",
            notes=payload.notes,
            sent_by=self._name(user, "Staff"),
            sent_at=datetime.now(),
        )
        for product, quantity, note in planned:
            transfer.items.append(
                StockTransferItem(product_id=product.id, quantity=quantity, note=note)
            )
        self.db.add(transfer)
        self.db.flush()  # gives every item an id for its batches
        for item, (product, quantity, _) in zip(transfer.items, planned):
            send_batches(self.db, "TRANSFER", item.id, product, source, quantity)
            LocationStock.apply_delta(self.db, product, source, -quantity)
        self.db.commit()
        self.db.refresh(transfer)
        self._sync_alerts_safely()
        return render_transfer(transfer)

    # ------------------------------------------------------------------ #
    # Receive
    # ------------------------------------------------------------------ #
    def receive(
        self, transfer_id: int, payload: TransferReceive, user: User | None = None
    ) -> dict:
        """POST /api/transfers/{id}/receive - the receiving location confirms what arrived.

        Only the newly confirmed units are added, so a partial delivery can never be
        counted twice. close_short returns whatever did not arrive to the sender.
        """
        transfer = self._locked_transfer(transfer_id)
        if not transfer.is_open:
            raise ConflictError(f"Cannot receive a transfer in {transfer.status} status.")
        ensure_own_location(user, transfer.destination_location_id)

        destination = Location.find(self.db, transfer.destination_location_id)
        source = Location.find(self.db, transfer.source_location_id)

        if payload.items is None:
            quantities = {item.id: item.outstanding_quantity for item in transfer.items}
        else:
            quantities = {entry.item_id: entry.quantity for entry in payload.items}
            unknown = set(quantities) - {item.id for item in transfer.items}
            if unknown:
                raise NotFoundError(f"Unknown transfer item id(s): {sorted(unknown)}")

        lock_products(self.db, [item.product_id for item in transfer.items])
        planned: list[tuple[StockTransferItem, Product, int]] = []
        for item in transfer.items:
            delta = quantities.get(item.id, 0)
            if delta == 0:
                continue
            if delta > item.outstanding_quantity:
                raise ValidationError(
                    f"Cannot receive {delta} of '{item.product_name}'; "
                    f"only {item.outstanding_quantity} unit(s) are still in transit."
                )
            planned.append((item, self._product(item.product_id), delta))

        total_now = sum(delta for _, _, delta in planned)
        if total_now == 0 and not payload.close_short:
            raise ValidationError("Enter at least 1 unit received.")
        if payload.close_short and transfer.total_received + total_now == 0:
            raise ValidationError(
                "Nothing has been received yet. Cancel the transfer instead to return the units."
            )

        for item, product, delta in planned:
            LocationStock.apply_delta(self.db, product, destination, delta)
            deliver_batches(self.db, "TRANSFER", item.id, product, destination, delta)
            item.received_quantity += delta

        if payload.close_short:
            for item in transfer.items:
                missing = item.outstanding_quantity
                if missing > 0:
                    product = self._product(item.product_id)
                    LocationStock.apply_delta(self.db, product, source, missing)
                    deliver_batches(self.db, "TRANSFER", item.id, product, source, missing)
                    item.returned_quantity += missing

        transfer.status = "RECEIVED" if transfer.total_outstanding == 0 else "PARTIALLY_RECEIVED"
        transfer.received_by = self._name(user, "Staff")
        transfer.received_at = datetime.now()
        if payload.notes:
            transfer.notes = self._append_note(
                transfer.notes, f"Received ({total_now}): {payload.notes}"
            )
        self.db.commit()
        self.db.refresh(transfer)
        self._sync_alerts_safely()
        return render_transfer(transfer)

    # ------------------------------------------------------------------ #
    # Cancel
    # ------------------------------------------------------------------ #
    def cancel(self, transfer_id: int, user: User | None = None) -> dict:
        """POST /api/transfers/{id}/cancel - nothing arrived yet: return everything to the sender."""
        transfer = self._locked_transfer(transfer_id)
        if transfer.status != "IN_TRANSIT":
            raise ConflictError(
                "Only a transfer where nothing has been received can be cancelled. "
                "If part of it arrived, receive it with 'close short' instead."
            )
        ensure_own_location(user, transfer.source_location_id)
        source = Location.find(self.db, transfer.source_location_id)
        lock_products(self.db, [item.product_id for item in transfer.items])
        for item in transfer.items:
            outstanding = item.outstanding_quantity
            if outstanding > 0:
                product = self._product(item.product_id)
                LocationStock.apply_delta(self.db, product, source, outstanding)
                deliver_batches(self.db, "TRANSFER", item.id, product, source, outstanding)
                item.returned_quantity += outstanding
        transfer.status = "CANCELLED"
        transfer.cancelled_by = self._name(user, "Staff")
        transfer.cancelled_at = datetime.now()
        self.db.commit()
        self.db.refresh(transfer)
        self._sync_alerts_safely()
        return render_transfer(transfer)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _transfer(self, transfer_id: int) -> StockTransfer:
        transfer = StockTransfer.find(self.db, transfer_id)
        if transfer is None:
            raise NotFoundError(f"Transfer #{transfer_id} was not found.")
        return transfer

    def _locked_transfer(self, transfer_id: int) -> StockTransfer:
        """Load a transfer after row-locking it, so two people cannot receive it at once."""
        self.db.execute(
            select(StockTransfer.id).where(StockTransfer.id == transfer_id).with_for_update()
        ).all()
        self.db.expire_all()
        return self._transfer(transfer_id)

    def _location(self, location_id: int) -> Location:
        Location.ensure_defaults(self.db)
        location = Location.find(self.db, location_id)
        if location is None or not location.is_active:
            raise NotFoundError(f"Location #{location_id} was not found.")
        return location

    def _product(self, product_id: int) -> Product:
        product = Product.find(self.db, product_id)
        if product is None:
            raise NotFoundError(f"Product #{product_id} was not found.")
        return product

    @staticmethod
    def _name(user: User | None, fallback: str) -> str:
        return user.full_name[:80] if user else fallback

    @staticmethod
    def _append_note(existing: str | None, addition: str) -> str:
        text = f"{existing}\n{addition}" if existing else addition
        return text[:2000]

    def _sync_alerts_safely(self) -> None:
        try:
            Alert.synchronize(self.db)
        except Exception:
            self.db.rollback()
