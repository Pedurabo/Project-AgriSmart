"""Feed inventory domain; no network or real farm data required."""
from contextlib import contextmanager
from datetime import date
from agri_core.registry import new_id, required_text

MAX_INT = 2**63 - 1

def integer(value, minimum=0):
    if type(value) is not int or not minimum <= value <= MAX_INT:
        raise ValueError("Invalid integer quantity or cost")
    return value

def day(value):
    if not isinstance(value, str):
        raise ValueError("Date must be YYYY-MM-DD")
    if date.fromisoformat(value).isoformat() != value:
        raise ValueError("Date must be YYYY-MM-DD")
    return value

class FeedRegistry:
    def __init__(self, db):
        self.db = db

    @contextmanager
    def _write(self):
        if self.db.in_transaction:
            raise RuntimeError("Feed writes require an independent transaction")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def _farm(self, farm_id):
        if not self.db.execute("SELECT 1 FROM farms WHERE id=?", (farm_id,)).fetchone():
            raise ValueError("Farm not found")

    def _item(self, farm_id, item_id):
        row = self.db.execute("SELECT * FROM feed_items WHERE farm_id=? AND id=?", (farm_id,item_id)).fetchone()
        if row is None:
            raise ValueError("Feed item not found")
        return row

    def register_item(self, farm_id, code, name, low_stock_grams=0):
        identifier = new_id()
        with self._write():
            self._farm(farm_id)
            self.db.execute("INSERT INTO feed_items VALUES (?,?,?,?,?)",
                (identifier,farm_id,required_text(code),required_text(name),integer(low_stock_grams)))
        return identifier

    def register_supplier(self, farm_id, name):
        identifier = new_id()
        with self._write():
            self._farm(farm_id)
            self.db.execute("INSERT INTO feed_suppliers VALUES (?,?,?)",
                (identifier,farm_id,required_text(name)))
        return identifier

    def receive(self, farm_id, item_id, received_date, quantity_grams, total_ugx,
                source="purchase", supplier_id=None):
        received_date = day(received_date)
        quantity_grams = integer(quantity_grams,1)
        total_ugx = integer(total_ugx)
        if source not in ("purchase","opening","harvest"):
            raise ValueError("Invalid receipt source")
        if source == "purchase" and supplier_id is None:
            raise ValueError("Supplier required for purchase")
        if source != "purchase" and supplier_id is not None:
            raise ValueError("Supplier only applicable to purchases")
        identifier = new_id()
        with self._write():
            self._item(farm_id,item_id)
            if supplier_id is not None and not self.db.execute(
                "SELECT 1 FROM feed_suppliers WHERE farm_id=? AND id=?", (farm_id,supplier_id)).fetchone():
                raise ValueError("Supplier not found")
            # Keep aggregate quantities/values within SQLite signed integer bounds.
            stock = self.stock(farm_id,item_id)
            integer(stock["quantity_grams"]+quantity_grams)
            integer(stock["value_ugx"]+total_ugx)
            self.db.execute("""INSERT INTO feed_lots(id,farm_id,item_id,supplier_id,received_date,
                source,original_grams,remaining_grams,total_ugx,cost_remaining_ugx)
                VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (identifier,farm_id,item_id,supplier_id,received_date,source,
                 quantity_grams,quantity_grams,total_ugx,total_ugx))
        return identifier

    def issue(self, farm_id, item_id, issue_date, quantity_grams, purpose="feeding", notes=""):
        issue_date = day(issue_date)
        quantity_grams = integer(quantity_grams,1)
        if purpose not in ("feeding","waste") or not isinstance(notes,str):
            raise ValueError("Invalid issue purpose or notes")
        with self._write():
            return self._issue_locked(farm_id,item_id,issue_date,quantity_grams,purpose,notes)

    def _issue_locked(self, farm_id,item_id,issue_date,quantity_grams,purpose,notes):
        if not self.db.in_transaction:
            raise RuntimeError("FIFO allocation requires active transaction")
        identifier = new_id()
        self._item(farm_id,item_id)
        lots = self.db.execute("""SELECT * FROM feed_lots WHERE farm_id=? AND item_id=?
            AND remaining_grams>0 AND received_date<=? ORDER BY receipt_seq""",
            (farm_id,item_id,issue_date)).fetchall()
        if sum(r["remaining_grams"] for r in lots)<quantity_grams:
            raise ValueError("Insufficient eligible stock")
        # Historical records are not recosted: prohibit backdated issues relative to prior issues.
        prior = self.db.execute("SELECT MAX(issue_date) FROM feed_issues WHERE farm_id=? AND item_id=?",
                                (farm_id,item_id)).fetchone()[0]
        if prior is not None and issue_date < prior:
            raise ValueError("Backdated issues are not supported")
        needed = quantity_grams
        allocations = []
        for lot in lots:
            if not needed:
                break
            take = min(needed,lot["remaining_grams"])
            before = lot["original_grams"]-lot["remaining_grams"]
            # Cumulative integer allocation reconciles every UGX when a lot is exhausted.
            cost = (before+take)*lot["total_ugx"]//lot["original_grams"] - before*lot["total_ugx"]//lot["original_grams"]
            self.db.execute("UPDATE feed_lots SET remaining_grams=remaining_grams-?, cost_remaining_ugx=cost_remaining_ugx-? WHERE id=?",
                            (take,cost,lot["id"]))
            allocations.append((lot["id"],take,cost))
            needed -= take
        total = sum(a[2] for a in allocations)
        self.db.execute("INSERT INTO feed_issues VALUES (?,?,?,?,?,?,?,?)",
            (identifier,farm_id,item_id,issue_date,purpose,quantity_grams,total,notes))
        self.db.executemany("INSERT INTO feed_allocations VALUES (?,?,?,?,?,?)",
            [(farm_id,item_id,identifier,lot,take,cost) for lot,take,cost in allocations])
        return {"id":identifier,"quantity_grams":quantity_grams,"cost_ugx":total}

    def stock(self, farm_id,item_id):
        item = self._item(farm_id,item_id)
        row = self.db.execute("""SELECT COALESCE(SUM(remaining_grams),0), COALESCE(SUM(cost_remaining_ugx),0)
            FROM feed_lots WHERE farm_id=? AND item_id=?""",(farm_id,item_id)).fetchone()
        return {"quantity_grams":row[0],"value_ugx":row[1],"low_stock":row[0]<=item["low_stock_grams"]}

    def list_items(self,farm_id):
        self._farm(farm_id)
        return [dict(r) for r in self.db.execute("SELECT * FROM feed_items WHERE farm_id=? ORDER BY code",(farm_id,))]

    def list_suppliers(self,farm_id):
        self._farm(farm_id)
        return [dict(r) for r in self.db.execute("SELECT * FROM feed_suppliers WHERE farm_id=? ORDER BY name",(farm_id,))]

    def history(self,farm_id,item_id):
        self._item(farm_id,item_id)
        return [dict(r) for r in self.db.execute("SELECT * FROM feed_issues WHERE farm_id=? AND item_id=? ORDER BY rowid",(farm_id,item_id))]

    def receipts(self,farm_id,item_id):
        self._item(farm_id,item_id)
        return [dict(r) for r in self.db.execute("SELECT * FROM feed_lots WHERE farm_id=? AND item_id=? ORDER BY receipt_seq",(farm_id,item_id))]
