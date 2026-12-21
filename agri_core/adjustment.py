"""Explicit count corrections; no historical edits or silent valuation."""
from agri_core.recipe import RecipeRegistry
from agri_core.feed import day, integer
from agri_core.registry import new_id, required_text

class AdjustmentRegistry(RecipeRegistry):
    def correct_count(self,farm_id,item_id,code,counted_date,expected_grams,observed_grams,reason,gain_value_ugx=None):
        code, reason, counted_date = required_text(code), required_text(reason), day(counted_date)
        expected_grams, observed_grams = integer(expected_grams), integer(observed_grams)
        identifier = new_id()
        with self._write():
            stock = self.stock(farm_id,item_id)
            if stock["quantity_grams"] != expected_grams:
                raise ValueError("Stale count: refresh recorded stock")
            if self.db.execute("SELECT 1 FROM feed_stock_corrections WHERE farm_id=? AND code=?",
                               (farm_id,code)).fetchone():
                raise ValueError("Duplicate correction code")
            latest = self.db.execute("""SELECT MAX(d) FROM (
                SELECT MAX(received_date) AS d FROM feed_lots WHERE farm_id=? AND item_id=?
                UNION ALL SELECT MAX(issue_date) FROM feed_issues WHERE farm_id=? AND item_id=?)""",
                (farm_id,item_id,farm_id,item_id)).fetchone()[0]
            if latest is not None and counted_date<latest:
                raise ValueError("Count precedes recorded stock activity")
            delta=observed_grams-expected_grams
            if not delta:
                raise ValueError("No stock discrepancy")
            lot_id=issue_id=None
            if delta>0:
                cost=integer(gain_value_ugx)
                integer(stock["value_ugx"]+cost)
                lot_id=new_id()
                self.db.execute("""INSERT INTO feed_lots(id,farm_id,item_id,supplier_id,received_date,
                    source,original_grams,remaining_grams,total_ugx,cost_remaining_ugx)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (lot_id,farm_id,item_id,None,counted_date,"adjustment",delta,delta,cost,cost))
            else:
                if gain_value_ugx is not None:
                    raise ValueError("Stock loss must use FIFO cost")
                issue=self._issue_locked(farm_id,item_id,counted_date,-delta,"adjustment",reason)
                cost,issue_id=issue["cost_ugx"],issue["id"]
            self.db.execute("INSERT INTO feed_stock_corrections VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (identifier,farm_id,item_id,code,counted_date,reason,expected_grams,observed_grams,cost,lot_id,issue_id))
        return {"id":identifier,"delta_grams":delta,"cost_ugx":cost,"lot_id":lot_id,"issue_id":issue_id}

    def corrections(self,farm_id,item_id):
        self._item(farm_id,item_id)
        return [dict(r) for r in self.db.execute("""SELECT *, observed_grams-before_grams AS delta_grams
            FROM feed_stock_corrections WHERE farm_id=? AND item_id=? ORDER BY rowid""",(farm_id,item_id))]
