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
    purchase_order_line_id = db.Column(db.Integer, db.ForeignKey("inventory_purchase_order_lines.id"))
    delta = db.Column(Numeric(12, 3), nullable=False)
    reason = db.Column(db.String(240), nullable=False)
    lot_number = db.Column(db.String(100))
    expiry_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    item = db.relationship(InventoryItem)
    location = db.relationship(InventoryLocation)
    receipt = db.relationship("InventoryReceipt", back_populates="movement", uselist=False)
    purchase_order_line = db.relationship("InventoryPurchaseOrderLine")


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
    purchase_order_line_id = db.Column(db.Integer, db.ForeignKey("inventory_purchase_order_lines.id"))
    delivery_reference = db.Column(db.String(120))
    lot_number = db.Column(db.String(100), nullable=False)
    expiry_date = db.Column(db.Date)
    quantity = db.Column(Numeric(12, 3), nullable=False)
    unit_cost = db.Column(Numeric(12, 3))
    available_quantity = db.Column(Numeric(12, 3), nullable=False, default=0)
    recorded_at = db.Column(db.DateTime(timezone=True), nullable=False,
                            default=lambda: datetime.now(timezone.utc))
    status = db.Column(db.String(32), nullable=False, default="Pending inspection")
    accepted_at = db.Column(db.DateTime(timezone=True))
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    inspection_notes = db.Column(db.Text)
    discrepancy_notes = db.Column(db.Text)
    exception_reason = db.Column(db.String(240))
    inspection_decided_at = db.Column(db.DateTime(timezone=True))
    inspector_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    item = db.relationship(InventoryItem)
    location = db.relationship(InventoryLocation)
    reviewer = db.relationship("User", foreign_keys=[reviewer_id])
    movement = db.relationship(InventoryMovement, back_populates="receipt", uselist=False)
    purchase_order_line = db.relationship("InventoryPurchaseOrderLine", back_populates="receipts")
    inspector = db.relationship("User", foreign_keys=[inspector_id])


class InventoryPurchaseOrder(db.Model):
    """Purchase order header shared by one or more order lines and drafts."""
    __tablename__ = "inventory_purchase_orders"
    id = db.Column(db.Integer, primary_key=True)
    eoffice_reference = db.Column(db.String(120), nullable=False, unique=True)
    supplier = db.Column(db.String(160), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False,
                           default=lambda: datetime.now(timezone.utc))
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_by = db.relationship("User", foreign_keys=[created_by_id])
    drafts = db.relationship("InventoryReplenishmentDraft", back_populates="purchase_order")
    lines = db.relationship("InventoryPurchaseOrderLine", back_populates="purchase_order",
                            cascade="all, delete-orphan")


class InventoryPurchaseOrderLine(db.Model):
    """E-office purchase order line recorded for internal receiving follow-up."""
    __tablename__ = "inventory_purchase_order_lines"
    id = db.Column(db.Integer, primary_key=True)
    eoffice_reference = db.Column(db.String(120), nullable=False, index=True)
    supplier = db.Column(db.String(160), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey("inventory_items.id"), nullable=False)
    ordered_quantity = db.Column(Numeric(12, 3), nullable=False)
    unit = db.Column(db.String(32), nullable=False)
    expected_delivery_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False,
                           default=lambda: datetime.now(timezone.utc))
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    purchase_order_id = db.Column(db.Integer, db.ForeignKey("inventory_purchase_orders.id"), index=True)
    item = db.relationship(InventoryItem)
    created_by = db.relationship("User", foreign_keys=[created_by_id])
    receipts = db.relationship(InventoryReceipt, back_populates="purchase_order_line")
    purchase_order = db.relationship(InventoryPurchaseOrder, back_populates="lines")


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
    purchase_order_id = db.Column(db.Integer, db.ForeignKey("inventory_purchase_orders.id"), index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False,
                           default=lambda: datetime.now(timezone.utc))
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    item = db.relationship(InventoryItem)
    reviewer = db.relationship("User", foreign_keys=[reviewer_id])
    decision = db.relationship("InventoryReplenishmentDecision", back_populates="draft", uselist=False)
    purchase_order = db.relationship(InventoryPurchaseOrder, back_populates="drafts")


class InventoryReplenishmentDecision(db.Model):
    """One internal procurement follow-up decision per replenishment draft."""
    __tablename__ = "inventory_replenishment_decisions"
    id = db.Column(db.Integer, primary_key=True)
    draft_id = db.Column(db.Integer, db.ForeignKey("inventory_replenishment_drafts.id"), nullable=False, unique=True)
    outcome = db.Column(db.String(32), nullable=False)
    reason = db.Column(db.String(240), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    decided_at = db.Column(db.DateTime(timezone=True), nullable=False,
                           default=lambda: datetime.now(timezone.utc))
    order_info_updated = db.Column(db.Boolean, nullable=False, default=False)
    updated_order_reference = db.Column(db.String(120))
    updated_outstanding_quantity = db.Column(Numeric(12, 3))
    updated_expected_delivery_date = db.Column(db.Date)
    draft = db.relationship(InventoryReplenishmentDraft, back_populates="decision")
    reviewer = db.relationship("User", foreign_keys=[reviewer_id])
