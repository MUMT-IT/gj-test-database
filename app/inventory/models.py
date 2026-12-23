"""Database models for inventory catalog, balances, and movement history."""
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint
from sqlalchemy import Numeric

from app import db


class InventoryLocation(db.Model):
    __tablename__ = "inventory_locations"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    code = db.Column(db.String(24), unique=True, nullable=False)


class InventoryItem(db.Model):
    __tablename__ = "inventory_items"
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(80), nullable=False, default="General")
    unit = db.Column(db.String(32), nullable=False, default="each")
    supplier = db.Column(db.String(160))
    responsible_person = db.Column(db.String(120))
    notes = db.Column(db.Text)
    reorder_level = db.Column(Numeric(12, 3), nullable=True, default=None)
    max_quantity = db.Column(Numeric(12, 3))
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    location_id = db.Column(db.Integer, db.ForeignKey("inventory_locations.id"), nullable=False)
    location = db.relationship(InventoryLocation)
    stock = db.relationship("InventoryStock", back_populates="item", cascade="all, delete-orphan")

    @property
    def quantity(self):
        return sum(row.quantity for row in self.stock)


class InventoryStock(db.Model):
    __tablename__ = "inventory_stock"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_inventory_stock_nonnegative"),
        db.UniqueConstraint("item_id", "location_id", name="uq_inventory_stock_item_location"),
    )
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("inventory_items.id", ondelete="CASCADE"), nullable=False)
    location_id = db.Column(db.Integer, db.ForeignKey("inventory_locations.id"), nullable=False)
    quantity = db.Column(Numeric(12, 3), nullable=False, default=0)
    item = db.relationship(InventoryItem, back_populates="stock")
    location = db.relationship(InventoryLocation)


class InventoryMovement(db.Model):
    __tablename__ = "inventory_movements"
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("inventory_items.id"), nullable=False)
    location_id = db.Column(db.Integer, db.ForeignKey("inventory_locations.id"), nullable=False)
    receipt_id = db.Column(db.Integer, db.ForeignKey("inventory_receipts.id"), nullable=True)
    delta = db.Column(Numeric(12, 3), nullable=False)
    reason = db.Column(db.String(240), nullable=False)
    lot_number = db.Column(db.String(100))
    expiry_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    item = db.relationship(InventoryItem)
    location = db.relationship(InventoryLocation)
    receipt = db.relationship("InventoryReceipt", back_populates="movement", uselist=False)


db.Index(
    "uq_inventory_movement_receipt_id", InventoryMovement.receipt_id, unique=True,
    postgresql_where=InventoryMovement.delta > 0,
    sqlite_where=InventoryMovement.delta > 0,
)


class InventoryReceipt(db.Model):
    """Incoming lot recorded for inspection; does not alter available stock."""
    __tablename__ = "inventory_receipts"
    __table_args__ = (CheckConstraint("available_quantity >= 0", name="ck_inventory_receipts_available_nonnegative"),)
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("inventory_items.id"), nullable=False)
    location_id = db.Column(db.Integer, db.ForeignKey("inventory_locations.id"), nullable=False)
    lot_number = db.Column(db.String(100), nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)
    quantity = db.Column(Numeric(12, 3), nullable=False)
    available_quantity = db.Column(Numeric(12, 3), nullable=False, default=0)
    recorded_at = db.Column(db.DateTime(timezone=True), nullable=False,
                            default=lambda: datetime.now(timezone.utc))
    status = db.Column(db.String(32), nullable=False, default="Pending inspection")
    accepted_at = db.Column(db.DateTime(timezone=True))
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    item = db.relationship(InventoryItem)
    location = db.relationship(InventoryLocation)
    reviewer = db.relationship("User", foreign_keys=[reviewer_id])
    movement = db.relationship(InventoryMovement, back_populates="receipt", uselist=False)


class InventoryReplenishmentDraft(db.Model):
    """Internal proposal and immutable stock/order snapshot at review time."""
    __tablename__ = "inventory_replenishment_drafts"
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("inventory_items.id"), nullable=False)
    proposed_quantity = db.Column(Numeric(12, 3), nullable=False)
    reason = db.Column(db.String(240), nullable=False)
    usable_quantity_snapshot = db.Column(Numeric(12, 3), nullable=False)
    unit_snapshot = db.Column(db.String(32), nullable=False)
    min_snapshot = db.Column(Numeric(12, 3))
    max_snapshot = db.Column(Numeric(12, 3))
    orders_checked = db.Column(db.Boolean, nullable=False)
    order_reference = db.Column(db.String(120))
    outstanding_quantity = db.Column(Numeric(12, 3))
    expected_delivery_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False,
                           default=lambda: datetime.now(timezone.utc))
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    item = db.relationship(InventoryItem)
    reviewer = db.relationship("User", foreign_keys=[reviewer_id])
