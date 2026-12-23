"""Inventory demo routes and deterministic stock operations."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError
from sqlalchemy import or_

from app import db
from . import inventory_bp
from .models import (InventoryItem, InventoryLocation, InventoryMovement, InventoryReceipt,
                     InventoryPurchaseOrder, InventoryPurchaseOrderLine, InventoryReplenishmentDecision,
                     InventoryReplenishmentDraft, InventoryStock)


def eligible_lot_query(item_id, location_id):
    """Lots issuable today: approved, positive balance, and not expired."""
    return (InventoryReceipt.query.filter_by(item_id=item_id, location_id=location_id, status="Accepted")
            .filter(InventoryReceipt.available_quantity > 0,
                    or_(InventoryReceipt.expiry_date.is_(None), InventoryReceipt.expiry_date >= date.today()))
            .order_by(InventoryReceipt.expiry_date, InventoryReceipt.id))


def item_available_quantity(item):
    """Item-wide usable quantity, retaining legacy stock whose lot is unknown."""
    tracked_lots = InventoryReceipt.query.filter_by(item_id=item.id, status="Accepted").filter(
        InventoryReceipt.available_quantity > 0
    ).all()
    tracked_total = sum((lot.available_quantity for lot in tracked_lots), Decimal("0"))
    eligible_total = sum((lot.available_quantity for lot in tracked_lots
                          if lot.expiry_date is None or lot.expiry_date >= date.today()), Decimal("0"))
    unknown_lot_quantity = max(Decimal("0"), Decimal(item.quantity) - tracked_total)
    return unknown_lot_quantity + eligible_total


def record_movement(item, location, delta, reason, receipt=None):
    """Update aggregate stock and keep tracked receipt lots in sync."""
    row = InventoryStock.query.filter_by(item_id=item.id, location_id=location.id).with_for_update().first()
    if row is None:
        row = InventoryStock(item=item, location=location, quantity=0)
        db.session.add(row)
        db.session.flush()
    if row.quantity + delta < 0:
        raise ValueError("จำนวนคงเหลือไม่เพียงพอสำหรับการปรับยอดนี้")
    row.quantity += delta

    def add_movement(movement_delta, source_receipt=None):
        movement = InventoryMovement(item=item, location=location, delta=movement_delta, reason=reason.strip())
        if source_receipt is not None:
            movement.receipt = source_receipt
            movement.lot_number = source_receipt.lot_number
            movement.expiry_date = source_receipt.expiry_date
            movement.purchase_order_line_id = source_receipt.purchase_order_line_id
        db.session.add(movement)

    if delta < 0 and receipt is not None:
        issue_quantity = -delta
        receipt = InventoryReceipt.query.filter_by(id=receipt.id).with_for_update().first()
        if receipt is None or receipt.status != "Accepted":
            raise ValueError("ล็อตนี้ยังไม่ได้รับการอนุมัติ")
        if receipt.available_quantity < issue_quantity:
            raise ValueError("ล็อตนี้มีจำนวนคงเหลือไม่เพียงพอ")
        receipt.available_quantity -= issue_quantity
        add_movement(delta, receipt)
    elif delta < 0:
        remaining = -delta
        lots = (InventoryReceipt.query.filter_by(item_id=item.id, location_id=location.id, status="Accepted")
                .filter(InventoryReceipt.available_quantity > 0)
                .order_by(InventoryReceipt.expiry_date, InventoryReceipt.id).with_for_update().all())
        for lot in lots:
            if remaining <= 0:
                break
            used = min(lot.available_quantity, remaining)
            lot.available_quantity -= used
            remaining -= used
            add_movement(-used, lot)
        if remaining > 0:
            add_movement(-remaining)
    else:
        add_movement(delta, receipt)


@inventory_bp.route("/")
def index():
    if request.args.get("demo") == "1":
        db.create_all()
    items = InventoryItem.query.order_by(InventoryItem.name).all()
    locations = InventoryLocation.query.order_by(InventoryLocation.name).all()
    movements = InventoryMovement.query.order_by(InventoryMovement.created_at.desc()).limit(12).all()
    receipts = InventoryReceipt.query.order_by(InventoryReceipt.recorded_at.desc()).limit(12).all()
    issue_item_id = request.args.get("issue_item_id", type=int)
    issue_location_id = request.args.get("issue_location_id", type=int)
    eligible_lots = []
    if issue_item_id and issue_location_id:
        eligible_lots = eligible_lot_query(issue_item_id, issue_location_id).all()
    return render_template("inventory/index.html", items=items, locations=locations,
                           movements=movements, receipts=receipts, eligible_lots=eligible_lots,
                           issue_item_id=issue_item_id, issue_location_id=issue_location_id)


@inventory_bp.route("/purchase-orders", methods=["GET", "POST"])
def purchase_order_lines():
    if request.method == "POST":
        try:
            reference = request.form.get("eoffice_reference", "").strip()
            supplier = request.form.get("supplier", "").strip()
            draft_ids = {int(value) for value in request.form.getlist("draft_ids") if value.isdigit()}
            if not reference or not supplier:
                raise ValueError("กรุณาระบุเลขที่ E-office และผู้ขาย")
            if InventoryPurchaseOrder.query.filter_by(eoffice_reference=reference).first():
                raise ValueError("เลขที่ใบสั่งซื้อนี้ถูกใช้แล้ว")
            drafts = []
            if draft_ids:
                drafts = (InventoryReplenishmentDraft.query.filter(
                    InventoryReplenishmentDraft.id.in_(draft_ids)
                ).with_for_update().all())
                if len(drafts) != len(draft_ids) or any(
                    draft.decision is None or draft.decision.outcome != "approved" or draft.purchase_order_id is not None
                    for draft in drafts
                ):
                    raise ValueError("มีร่างที่ไม่เข้าเงื่อนไขหรือเชื่อมกับ PO แล้ว กรุณาโหลดหน้าใหม่")

            order = InventoryPurchaseOrder(
                eoffice_reference=reference, supplier=supplier,
                created_by=current_user if current_user.is_authenticated else None,
            )
            db.session.add(order)
            db.session.flush()
            for draft in drafts:
                draft.purchase_order = order

            date_value = request.form.get("expected_delivery_date", "").strip()
            expected_delivery_date = date.fromisoformat(date_value) if date_value else None
            created_by = current_user if current_user.is_authenticated else None
            if drafts:
                # One line per item and unit, combining selected draft proposals.
                totals = {}
                for draft in drafts:
                    key = (draft.item_id, draft.unit_snapshot)
                    totals[key] = totals.get(key, Decimal("0")) + draft.proposed_quantity
                lines_to_add = [InventoryPurchaseOrderLine(
                    purchase_order=order, eoffice_reference=reference, supplier=supplier,
                    item_id=item_id, ordered_quantity=quantity, unit=unit,
                    expected_delivery_date=expected_delivery_date, created_by=created_by,
                ) for (item_id, unit), quantity in totals.items()]
            else:
                item = db.session.get(InventoryItem, request.form.get("item_id", type=int))
                quantity = Decimal(request.form.get("ordered_quantity", "0"))
                unit = request.form.get("unit", "").strip()
                if not item or not unit:
                    raise ValueError("กรุณาระบุสินค้าและหน่วย")
                if not quantity.is_finite() or quantity <= 0:
                    raise ValueError("จำนวนสั่งซื้อต้องมากกว่าศูนย์")
                lines_to_add = [InventoryPurchaseOrderLine(
                    purchase_order=order, eoffice_reference=reference, supplier=supplier,
                    item=item, ordered_quantity=quantity, unit=unit,
                    expected_delivery_date=expected_delivery_date, created_by=created_by,
                )]
            db.session.add_all(lines_to_add)
            db.session.commit()
            return redirect(url_for("inventory.receiving_card", line_id=lines_to_add[0].id))
        except IntegrityError:
            db.session.rollback()
            flash("เลขที่ใบสั่งซื้อซ้ำ หรือมีร่างถูกเชื่อมกับ PO อื่นแล้ว", "danger")
        except (ValueError, TypeError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc), "danger")
    lines = InventoryPurchaseOrderLine.query.order_by(InventoryPurchaseOrderLine.created_at.desc()).all()
    items = InventoryItem.query.filter_by(is_active=True).order_by(InventoryItem.name).all()
    eligible_drafts = (InventoryReplenishmentDraft.query.join(InventoryReplenishmentDecision)
                       .filter(InventoryReplenishmentDecision.outcome == "approved",
                               InventoryReplenishmentDraft.purchase_order_id.is_(None))
                       .order_by(InventoryReplenishmentDraft.created_at.desc()).all())
    return render_template("inventory/purchase_order_lines.html", lines=lines, items=items,
                           eligible_drafts=eligible_drafts)


@inventory_bp.route("/purchase-orders/header/<int:order_id>", methods=["GET"])
def purchase_order_detail(order_id):
    order = db.session.get(InventoryPurchaseOrder, order_id)
    if order is None:
        flash("ไม่พบใบสั่งซื้อนี้", "danger")
        return redirect(url_for("inventory.purchase_order_lines"))
    return render_template("inventory/purchase_order_detail.html", order=order)


@inventory_bp.route("/purchase-orders/lines/<int:line_id>/edit", methods=["GET", "POST"])
def edit_purchase_order_line(line_id):
    line = db.session.get(InventoryPurchaseOrderLine, line_id)
    if line is None:
        flash("ไม่พบรายการสั่งซื้อนี้", "danger")
        return redirect(url_for("inventory.purchase_order_lines"))
    if request.method == "POST":
        try:
            item = db.session.get(InventoryItem, request.form.get("item_id", type=int))
            quantity = Decimal(request.form.get("ordered_quantity", "0"))
            unit = request.form.get("unit", "").strip()
            date_value = request.form.get("expected_delivery_date", "").strip()
            if item is None or not unit or not quantity.is_finite() or quantity <= 0:
                raise ValueError("กรุณาระบุสินค้า หน่วย และจำนวนที่มากกว่าศูนย์")
            if line.receipts and item.id != line.item_id:
                raise ValueError("เปลี่ยนสินค้าไม่ได้หลังจากมีประวัติรับของในรายการนี้")
            line.item = item
            line.ordered_quantity = quantity
            line.unit = unit
            line.expected_delivery_date = date.fromisoformat(date_value) if date_value else None
            db.session.commit()
            flash("แก้ไขรายการสั่งซื้อแล้ว", "success")
            if line.purchase_order_id:
                return redirect(url_for("inventory.purchase_order_detail", order_id=line.purchase_order_id))
            return redirect(url_for("inventory.receiving_card", line_id=line.id))
        except (ValueError, TypeError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc), "danger")
    items = InventoryItem.query.filter_by(is_active=True).order_by(InventoryItem.name).all()
    return render_template("inventory/purchase_order_line_edit.html", line=line, items=items)


@inventory_bp.route("/purchase-orders/<int:line_id>/receiving-card", methods=["GET"])
def receiving_card(line_id):
    line = db.session.get(InventoryPurchaseOrderLine, line_id)
    if line is None:
        flash("ไม่พบรายการสั่งซื้อนี้", "danger")
        return redirect(url_for("inventory.purchase_order_lines"))
    receipts = InventoryReceipt.query.filter_by(purchase_order_line_id=line.id).order_by(
        InventoryReceipt.recorded_at, InventoryReceipt.id).all()
    accepted = sum((r.quantity for r in receipts if r.status == "Accepted"), Decimal("0"))
    pending = sum((r.quantity for r in receipts if r.status == "Pending inspection"), Decimal("0"))
    exceptions = sum((r.quantity for r in receipts if r.status == "Exception"), Decimal("0"))
    remaining_due = max(Decimal("0"), line.ordered_quantity - accepted - pending)
    locations = InventoryLocation.query.order_by(InventoryLocation.name).all()
    return render_template("inventory/receiving_card.html", line=line, receipts=receipts,
                           accepted_quantity=accepted, pending_quantity=pending,
                           exception_quantity=exceptions, remaining_due=remaining_due,
                           locations=locations)


@inventory_bp.route("/purchase-orders/<int:line_id>/deliveries", methods=["POST"])
def record_po_delivery(line_id):
    line = db.session.get(InventoryPurchaseOrderLine, line_id)
    location = db.session.get(InventoryLocation, request.form.get("location_id", type=int))
    try:
        quantity = Decimal(request.form.get("quantity", "0"))
        unit_cost_value = request.form.get("unit_cost", "").strip()
        unit_cost = Decimal(unit_cost_value) if unit_cost_value else None
        lot_number = request.form.get("lot_number", "").strip()
        date_value = request.form.get("expiry_date", "").strip()
        if line is None or location is None:
            raise ValueError("กรุณาเลือกใบสั่งซื้อและสถานที่รับเข้าให้ถูกต้อง")
        if not quantity.is_finite() or quantity <= 0 or not lot_number:
            raise ValueError("กรุณาระบุจำนวนที่มากกว่าศูนย์และหมายเลขล็อต")
        if unit_cost is not None and (not unit_cost.is_finite() or unit_cost < 0):
            raise ValueError("ต้นทุนต่อหน่วยต้องเป็นศูนย์หรือมากกว่า")
        receipt = InventoryReceipt(
            item_id=line.item_id, location_id=location.id, purchase_order_line_id=line.id,
            delivery_reference=request.form.get("delivery_reference", "").strip() or None,
            lot_number=lot_number,
            expiry_date=date.fromisoformat(date_value) if date_value else None,
            quantity=quantity, unit_cost=unit_cost, status="Pending inspection",
            discrepancy_notes=request.form.get("discrepancy_notes", "").strip() or None,
        )
        db.session.add(receipt)
        db.session.commit()
        flash("บันทึกของที่มาถึงแล้ว รายการยังรอตรวจรับและยังไม่เพิ่มในยอดใช้ได้", "success")
    except (ValueError, TypeError, InvalidOperation) as exc:
        db.session.rollback()
        flash(str(exc), "danger")
    return redirect(url_for("inventory.receiving_card", line_id=line_id))


@inventory_bp.route("/review")
def stock_review():
    today = date.today()
    items = InventoryItem.query.filter_by(is_active=True).order_by(InventoryItem.sku).all()
    low_stock = []
    for item in items:
        available_quantity = item_available_quantity(item)
        if item.reorder_level is not None and available_quantity <= item.reorder_level:
            low_stock.append((item, available_quantity))

    expiry_lots = (InventoryReceipt.query.filter_by(status="Accepted")
                   .filter(InventoryReceipt.available_quantity > 0,
                           InventoryReceipt.expiry_date.isnot(None),
                           InventoryReceipt.expiry_date <= today + timedelta(days=30))
                   .join(InventoryItem).filter(InventoryItem.is_active.is_(True))
                   .order_by(InventoryReceipt.expiry_date, InventoryReceipt.id).all())
    drafts = InventoryReplenishmentDraft.query.order_by(InventoryReplenishmentDraft.created_at.desc()).limit(20).all()
    return render_template("inventory/review.html", low_stock=low_stock,
                           expiry_lots=expiry_lots, drafts=drafts, today=today,
                           window_end=today + timedelta(days=30))


@inventory_bp.route("/review/items/<int:item_id>/replenishment-draft", methods=["GET", "POST"])
def replenishment_draft(item_id):
    item = db.session.get(InventoryItem, item_id)
    if item is None or not item.is_active or item.reorder_level is None:
        flash("ไม่พบสินค้าที่กำหนด MIN และใช้งานอยู่", "danger")
        return redirect(url_for("inventory.stock_review"))

    if request.method == "POST":
        try:
            proposed_quantity = Decimal(request.form.get("proposed_quantity", "0"))
            reason = request.form.get("reason", "").strip()
            orders_checked = request.form.get("orders_checked") == "1"
            if not proposed_quantity.is_finite() or proposed_quantity <= 0:
                raise ValueError("จำนวนที่เสนอควรมากกว่าศูนย์")
            if not reason or len(reason) > 240:
                raise ValueError("กรุณาระบุเหตุผลสั้น ๆ ไม่เกิน 240 ตัวอักษร")

            order_reference = None
            outstanding_quantity = None
            expected_delivery_date = None
            if orders_checked:
                outstanding_quantity = Decimal(request.form.get("outstanding_quantity", "0"))
                if not outstanding_quantity.is_finite() or outstanding_quantity < 0:
                    raise ValueError("จำนวนค้างส่งต้องเป็นศูนย์หรือมากกว่า")
                if outstanding_quantity > 0:
                    order_reference = request.form.get("order_reference", "").strip() or None
                    delivery_value = request.form.get("expected_delivery_date", "").strip()
                    expected_delivery_date = date.fromisoformat(delivery_value) if delivery_value else None
                else:
                    outstanding_quantity = Decimal("0")

            draft = InventoryReplenishmentDraft(
                item=item,
                proposed_quantity=proposed_quantity,
                reason=reason,
                usable_quantity_snapshot=item_available_quantity(item),
                unit_snapshot=item.unit,
                min_snapshot=item.reorder_level,
                max_snapshot=item.max_quantity,
                orders_checked=orders_checked,
                order_reference=order_reference,
                outstanding_quantity=outstanding_quantity,
                expected_delivery_date=expected_delivery_date,
                reviewer=current_user if current_user.is_authenticated else None,
            )
            db.session.add(draft)
            db.session.commit()
            flash("บันทึกร่างข้อเสนอเติมสินค้าแล้ว โดยไม่มีการเปลี่ยนยอดคลังหรือส่งคำสั่งซื้อ", "success")
            return redirect(url_for("inventory.view_replenishment_draft", draft_id=draft.id))
        except (ValueError, TypeError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc), "danger")

    return render_template("inventory/replenishment_draft.html", item=item,
                           usable_quantity=item_available_quantity(item))


@inventory_bp.route("/review/drafts/<int:draft_id>", methods=["GET", "POST"])
def view_replenishment_draft(draft_id):
    draft = db.session.get(InventoryReplenishmentDraft, draft_id)
    if draft is None:
        flash("ไม่พบร่างข้อเสนอนี้", "danger")
        return redirect(url_for("inventory.stock_review"))

    if request.method == "POST":
        try:
            locked_draft = (InventoryReplenishmentDraft.query.filter_by(id=draft_id)
                            .with_for_update().first())
            if locked_draft is None:
                raise ValueError("ไม่พบร่างข้อเสนอนี้")
            if InventoryReplenishmentDecision.query.filter_by(draft_id=draft_id).first():
                flash("ร่างนี้มีผลการพิจารณาแล้ว ไม่สามารถบันทึกซ้ำได้", "warning")
                return redirect(url_for("inventory.view_replenishment_draft", draft_id=draft_id))

            outcome = request.form.get("outcome", "").strip()
            reason = request.form.get("decision_reason", "").strip()
            if outcome not in {"approved", "clarification", "closed"}:
                raise ValueError("กรุณาเลือกผลการพิจารณา")
            if not reason or len(reason) > 240:
                raise ValueError("กรุณาระบุเหตุผลไม่เกิน 240 ตัวอักษร")

            order_info_updated = request.form.get("order_info_updated") == "1"
            updated_order_reference = None
            updated_outstanding_quantity = None
            updated_expected_delivery_date = None
            if order_info_updated:
                updated_outstanding_quantity = Decimal(request.form.get("updated_outstanding_quantity", "0"))
                if not updated_outstanding_quantity.is_finite() or updated_outstanding_quantity < 0:
                    raise ValueError("จำนวนค้างส่งต้องเป็นศูนย์หรือมากกว่า")
                if updated_outstanding_quantity > 0:
                    updated_order_reference = request.form.get("updated_order_reference", "").strip() or None
                    date_value = request.form.get("updated_expected_delivery_date", "").strip()
                    updated_expected_delivery_date = date.fromisoformat(date_value) if date_value else None
                else:
                    updated_outstanding_quantity = Decimal("0")

            decision = InventoryReplenishmentDecision(
                draft=locked_draft,
                outcome=outcome,
                reason=reason,
                reviewer=current_user if current_user.is_authenticated else None,
                order_info_updated=order_info_updated,
                updated_order_reference=updated_order_reference,
                updated_outstanding_quantity=updated_outstanding_quantity,
                updated_expected_delivery_date=updated_expected_delivery_date,
            )
            db.session.add(decision)
            db.session.commit()
            flash("บันทึกผลการพิจารณาแล้ว", "success")
            return redirect(url_for("inventory.view_replenishment_draft", draft_id=draft_id))
        except IntegrityError:
            db.session.rollback()
            flash("ร่างนี้มีผลการพิจารณาแล้ว ไม่สามารถบันทึกซ้ำได้", "warning")
        except (ValueError, TypeError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc), "danger")

    draft = db.session.get(InventoryReplenishmentDraft, draft_id)
    current_quantity = item_available_quantity(draft.item)
    return render_template("inventory/replenishment_draft_detail.html", draft=draft,
                           current_quantity=current_quantity)


@inventory_bp.route("/seed", methods=["POST"])
def seed():
    if InventoryItem.query.first():
        flash("มีข้อมูลคลังตัวอย่างอยู่แล้ว", "info")
        return redirect(url_for("inventory.index"))
    locations = [InventoryLocation(name="คลังหลัก", code="MAIN"), InventoryLocation(name="โต๊ะปฏิบัติการ", code="LAB")]
    db.session.add_all(locations)
    db.session.flush()
    samples = [("REAG-001", "ชุดน้ำยาตรวจ CBC", "น้ำยา", "ชุด", 5, 24),
               ("PPE-014", "ถุงมือไนไตรล์ (M)", "อุปกรณ์ป้องกัน", "กล่อง", 10, 38),
               ("TUBE-003", "หลอดเก็บเลือด EDTA 2 มล.", "วัสดุสิ้นเปลือง", "แพ็ก", 8, 4),
               ("CTRL-009", "สารควบคุมคุณภาพ ระดับ 1", "สารควบคุม", "ขวด", 3, 11)]
    for i, (sku, name, category, unit, threshold, qty) in enumerate(samples):
        item = InventoryItem(sku=sku, name=name, category=category, unit=unit, reorder_level=threshold,
                             location=locations[i % len(locations)])
        db.session.add(item)
        db.session.flush()
        record_movement(item, item.location, qty, "ยอดตั้งต้นสำหรับข้อมูลตัวอย่าง")
    db.session.commit()
    flash("โหลดรายการสินค้าและยอดคงเหลือตัวอย่างแล้ว", "success")
    return redirect(url_for("inventory.index"))


@inventory_bp.route("/items", methods=["POST"])
def add_item():
    sku, name = request.form.get("sku", "").strip(), request.form.get("name", "").strip()
    location = db.session.get(InventoryLocation, request.form.get("location_id", type=int))
    try:
        threshold_value = request.form.get("reorder_level", "").strip()
        threshold = Decimal(threshold_value) if threshold_value else None
        maximum_value = request.form.get("max_quantity", "").strip()
        maximum = Decimal(maximum_value) if maximum_value else None
        if not sku or not name or not location or (threshold is not None and
                (not threshold.is_finite() or threshold < 0)):
            raise ValueError("กรุณาระบุรหัสสินค้า ชื่อสินค้า สถานที่จัดเก็บ และจุดสั่งซื้อที่ไม่ติดลบ")
        if maximum is not None and (not maximum.is_finite() or maximum < 0 or
                                    (threshold is not None and maximum < threshold)):
            raise ValueError("จำนวนสูงสุดต้องไม่น้อยกว่าจุดสั่งซื้อ")
        if InventoryItem.query.filter_by(sku=sku).first():
            raise ValueError("รหัสสินค้านี้มีอยู่แล้ว")
        item = InventoryItem(sku=sku, name=name, category=request.form.get("category", "General").strip() or "General",
                             unit=request.form.get("unit", "each").strip() or "each", reorder_level=threshold,
                             max_quantity=maximum, supplier=request.form.get("supplier", "").strip() or None,
                             responsible_person=request.form.get("responsible_person", "").strip() or None,
                             notes=request.form.get("notes", "").strip() or None,
                             is_active=request.form.get("is_active", "1") == "1", location=location)
        db.session.add(item)
        db.session.commit()
        flash("เพิ่มสินค้าแล้ว", "success")
    except (ValueError, InvalidOperation) as exc:
        db.session.rollback()
        flash(str(exc), "danger")
    return redirect(url_for("inventory.index"))


@inventory_bp.route("/adjust", methods=["POST"])
def adjust():
    try:
        item = db.session.get(InventoryItem, request.form.get("item_id", type=int))
        location = db.session.get(InventoryLocation, request.form.get("location_id", type=int))
        delta = Decimal(request.form.get("delta", "0"))
        reason = request.form.get("reason", "").strip()
        if not item or not location or not delta.is_finite() or delta == 0 or not reason:
            raise ValueError("กรุณาเลือกสินค้าและสถานที่ ระบุจำนวนที่ไม่เป็นศูนย์ และระบุเหตุผล")
        if not item.is_active:
            raise ValueError("สินค้าเลิกใช้งานแล้ว ไม่สามารถปรับยอดได้")
        record_movement(item, location, delta, reason)
        db.session.commit()
        flash("บันทึกการปรับยอดคงคลังแล้ว", "success")
    except (ValueError, TypeError, InvalidOperation) as exc:
        db.session.rollback()
        flash(str(exc), "danger")
    return redirect(url_for("inventory.index"))


@inventory_bp.route("/receive", methods=["POST"])
def receive_lot():
    item = db.session.get(InventoryItem, request.form.get("item_id", type=int))
    location = db.session.get(InventoryLocation, request.form.get("location_id", type=int))
    lot_number = request.form.get("lot_number", "").strip()
    expiry_value = request.form.get("expiry_date", "").strip()
    try:
        quantity = Decimal(request.form.get("quantity", "0"))
        expiry_date = date.fromisoformat(expiry_value) if expiry_value else None
        unit_cost_value = request.form.get("unit_cost", "").strip()
        unit_cost = Decimal(unit_cost_value) if unit_cost_value else None
        if not item or not location:
            raise ValueError("กรุณาเลือกสินค้าและสถานที่รับเข้าที่ถูกต้อง")
        if not item.is_active:
            raise ValueError("สินค้าเลิกใช้งานแล้ว ไม่สามารถรับล็อตได้")
        if not lot_number:
            raise ValueError("กรุณาระบุหมายเลขล็อต")
        if not quantity.is_finite() or quantity <= 0:
            raise ValueError("จำนวนต้องมากกว่าศูนย์")
        if unit_cost is not None and (not unit_cost.is_finite() or unit_cost < 0):
            raise ValueError("ต้นทุนต่อหน่วยต้องเป็นศูนย์หรือมากกว่า")
        db.session.add(InventoryReceipt(item=item, location=location, lot_number=lot_number,
                                        expiry_date=expiry_date, quantity=quantity,
                                        unit_cost=unit_cost,
                                        delivery_reference=request.form.get("delivery_reference", "").strip() or None,
                                        discrepancy_notes=request.form.get("discrepancy_notes", "").strip() or None,
                                        status="Pending inspection"))
        db.session.commit()
        flash("บันทึกรับล็อตแล้ว และกำลังรอตรวจสอบ", "success")
    except (ValueError, TypeError, InvalidOperation):
        db.session.rollback()
        flash("กรุณาตรวจสอบสินค้า สถานที่ หมายเลขล็อต วันหมดอายุ และจำนวนที่ต้องมากกว่าศูนย์", "danger")
    return redirect(url_for("inventory.index"))


@inventory_bp.route("/locations", methods=["POST"])
def add_location():
    code = request.form.get("code", "").strip().upper()
    name = request.form.get("name", "").strip()
    if not code or not name:
        flash("กรุณาระบุรหัสและชื่อตำแหน่งจัดเก็บ", "danger")
    elif InventoryLocation.query.filter((InventoryLocation.code == code) | (InventoryLocation.name == name)).first():
        flash("รหัสหรือชื่อตำแหน่งจัดเก็บนี้มีอยู่แล้ว", "danger")
    else:
        db.session.add(InventoryLocation(code=code, name=name))
        db.session.commit()
        flash("เพิ่มตำแหน่งจัดเก็บแล้ว", "success")
    return redirect(url_for("inventory.index"))


@inventory_bp.route("/receipts/<int:receipt_id>/accept", methods=["POST"])
def accept_receipt(receipt_id):
    try:
        receipt = InventoryReceipt.query.filter_by(id=receipt_id).with_for_update().first()
        if receipt is None:
            flash("ไม่พบรายการรับล็อตนี้", "danger")
            return redirect(url_for("inventory.index"))
        if receipt.status != "Pending inspection":
            flash("ล็อตนี้ได้รับการตรวจรับไปแล้ว ไม่มีการปรับยอดซ้ำ", "info")
            if receipt.purchase_order_line_id:
                return redirect(url_for("inventory.receiving_card", line_id=receipt.purchase_order_line_id))
            return redirect(url_for("inventory.index"))

        now = datetime.now(timezone.utc)
        movement_text = f"รับล็อต {receipt.lot_number} หลังตรวจสอบ"
        if receipt.expiry_date:
            movement_text += f" (หมดอายุ {receipt.expiry_date.isoformat()})"
        record_movement(
            receipt.item, receipt.location, receipt.quantity, movement_text, receipt=receipt
        )
        receipt.status = "Accepted"
        receipt.accepted_at = now
        receipt.available_quantity = receipt.quantity
        receipt.inspection_decided_at = now
        receipt.inspection_notes = request.form.get("inspection_notes", "").strip() or None
        if current_user.is_authenticated:
            receipt.reviewer = current_user
            receipt.inspector = current_user
        db.session.commit()
        flash("ตรวจรับล็อตแล้ว และเพิ่มจำนวนเข้าคลังเรียบร้อย", "success")
    except IntegrityError:
        db.session.rollback()
        flash("ล็อตนี้ได้รับการตรวจรับแล้ว ไม่มีการปรับยอดซ้ำ", "info")
    receipt = db.session.get(InventoryReceipt, receipt_id)
    if receipt and receipt.purchase_order_line_id:
        return redirect(url_for("inventory.receiving_card", line_id=receipt.purchase_order_line_id))
    return redirect(url_for("inventory.index"))


@inventory_bp.route("/receipts/<int:receipt_id>/exception", methods=["POST"])
def receipt_exception(receipt_id):
    line_id = None
    try:
        receipt = InventoryReceipt.query.filter_by(id=receipt_id).with_for_update().first()
        if receipt is None:
            raise ValueError("ไม่พบรายการรับล็อตนี้")
        if receipt.status != "Pending inspection":
            raise ValueError("รายการนี้ได้รับผลตรวจรับแล้ว ไม่สามารถบันทึกซ้ำได้")
        line_id = receipt.purchase_order_line_id
        reason = request.form.get("exception_reason", "").strip()
        if not reason or len(reason) > 240:
            raise ValueError("กรุณาระบุเหตุผลของข้อยกเว้นไม่เกิน 240 ตัวอักษร")
        receipt.status = "Exception"
        receipt.exception_reason = reason
        receipt.inspection_notes = request.form.get("inspection_notes", "").strip() or None
        receipt.inspection_decided_at = datetime.now(timezone.utc)
        if current_user.is_authenticated:
            receipt.inspector = current_user
        db.session.commit()
        flash("บันทึกข้อยกเว้นแล้ว รายการยังไม่เพิ่มในยอดใช้ได้", "warning")
    except (ValueError, IntegrityError) as exc:
        db.session.rollback()
        flash(str(exc), "danger")
    if line_id:
        return redirect(url_for("inventory.receiving_card", line_id=line_id))
    return redirect(url_for("inventory.index"))


@inventory_bp.route("/issue", methods=["POST"])
def issue_lot():
    item = db.session.get(InventoryItem, request.form.get("item_id", type=int))
    location = db.session.get(InventoryLocation, request.form.get("location_id", type=int))
    receipt = db.session.get(InventoryReceipt, request.form.get("receipt_id", type=int))
    try:
        quantity = Decimal(request.form.get("quantity", "0"))
        reason = request.form.get("reason", "").strip() or "เบิกจ่ายจากคลัง"
        if not item or not location or not receipt:
            raise ValueError("กรุณาเลือกสินค้า สถานที่ และล็อตที่ต้องการเบิก")
        if not quantity.is_finite() or quantity <= 0:
            raise ValueError("จำนวนเบิกต้องมากกว่าศูนย์")
        if not item.is_active:
            raise ValueError("สินค้าเลิกใช้งานแล้ว ไม่สามารถเบิกได้")
        if receipt.item_id != item.id or receipt.location_id != location.id:
            raise ValueError("ล็อตนี้ไม่ตรงกับสินค้าและสถานที่ที่เลือก")
        if receipt.status != "Accepted" or (receipt.expiry_date and receipt.expiry_date < date.today()):
            raise ValueError("ล็อตนี้ยังไม่อนุมัติหรือหมดอายุแล้ว")
        record_movement(item, location, -quantity, reason, receipt=receipt)
        db.session.commit()
        flash("บันทึกการเบิกจากล็อตแล้ว", "success")
    except (ValueError, TypeError, InvalidOperation) as exc:
        db.session.rollback()
        flash(str(exc), "danger")
    return redirect(url_for("inventory.index", issue_item_id=item.id if item else None,
                            issue_location_id=location.id if location else None))
