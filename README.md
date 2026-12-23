# GJ Test Database

## Inventory demo

This Flask app includes an inventory demo at `/inventory`. The screen supports
loading sample lab supplies, adding catalog items, receiving or issuing stock,
and reviewing recent stock movements. Stock cannot be reduced below zero, and
each accepted adjustment records a reason and timestamp.

The inventory tables are created by the existing Flask-Migrate setup. For a
local demo database, visit `/inventory?demo=1` once to create the inventory
tables, then press **Load sample data**. Normal production setup should use the
migration workflow (`flask db migrate` and `flask db upgrade`) rather than
creating tables from a request.

The inventory migrations create the catalog, storage locations, stock,
movement, and receipt tables. Apply new schema revisions with
`flask db upgrade`. Item records support supplier, responsible person, notes,
active status, minimum reorder quantity, optional maximum quantity, and
fractional quantities to three decimal places. Existing whole-number balances
are converted without changing their values.

The latest inventory revision links accepted receipts to their stock movement,
stores lot and expiry details on that movement, and records acceptance time and
the authenticated reviewer when one is signed in.

Lot issuing adds a remaining quantity to each receipt. Existing accepted
receipts migrate with zero lot-tracked quantity because historical lot issues
cannot be reconstructed; their current balance remains in aggregate stock as
unknown-lot stock. New receipt approvals add to both aggregate and lot balances.
Lot issues reduce both balances atomically. Unspecified negative stock
adjustments reduce tracked lots in expiry order, then unknown-lot stock.
The read-only Stock Review page is available at `/inventory/review`. Low-stock
checks compare item-wide MIN with usable item-wide stock; unset MIN values are
omitted, and expired tracked lots do not count as usable stock.
Low-stock items can open an internal replenishment draft that snapshots usable
quantity, unit, MIN/MAX, outstanding-order review state, and proposal details.
Drafts do not change inventory balances or send orders.
Drafts can be reviewed once with an internal decision (procurement follow-up,
clarification, or close without ordering). Decisions retain reviewer, time,
reason, and optional updated order inputs without changing the source draft.

PO lines can be recorded from **ใบสั่งซื้อ / ใบตรวจรับ** on the inventory
page. Each line opens a receiving card that supports multiple partial
deliveries. Deliveries remain pending until inspection acceptance posts stock;
exception outcomes retain their reason and do not post stock. The app does not
connect to E-office or contain a confirmed lab inspection checklist, so PO
references and inspection notes are entered manually.

### Extending with Instructum

Inventory behavior stays deterministic in `app/inventory.py`; the web routes
call `record_movement`, which enforces the nonnegative stock rule and writes a
movement record. This gives an Instructum experiment a stable execution seam:
define contextual inventory instructions (for example, emergency issue limits
or approval requirements), run scenarios against the domain operation, and
evaluate the resulting stock and movement records. Keep mandatory stock
invariants in application logic; instruction-following evaluation can be added
alongside those controls.

Storage locations can be added with a code and a descriptive name, such as a
room, cabinet, and shelf. Pending receipt records still do not alter available
stock. Inspection and release, issuing workflows, and user permissions remain
future increments.
