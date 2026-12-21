"""Record actual mixing; never prescribe animal rations."""
from agri_core.feed import FeedRegistry, integer, day
from agri_core.registry import new_id, required_text

class RecipeRegistry(FeedRegistry):
    def register_recipe(self, farm_id, name, output_item_id, ingredients):
        if not isinstance(ingredients, dict) or not ingredients:
            raise ValueError("Ingredient mapping required")
        name = required_text(name)
        identifier = new_id()
        with self._write():
            self._item(farm_id, output_item_id)
            for item, grams in ingredients.items():
                self._item(farm_id, item)
                integer(grams,1)
                if item == output_item_id:
                    raise ValueError("Output cannot be its own ingredient")
            integer(sum(ingredients.values()),1)
            self.db.execute("INSERT INTO feed_recipes VALUES (?,?,?,?)",
                            (identifier,farm_id,name,output_item_id))
            self.db.executemany("INSERT INTO feed_recipe_lines VALUES (?,?,?,?)",
                [(farm_id,identifier,item,grams) for item,grams in ingredients.items()])
        return identifier

    def mix(self, farm_id, recipe_id, code, mix_date, output_grams, multiplier=1):
        code, mix_date = required_text(code), day(mix_date)
        output_grams, multiplier = integer(output_grams,1), integer(multiplier,1)
        identifier, lot_id = new_id(), new_id()
        with self._write():
            recipe = self.db.execute("SELECT * FROM feed_recipes WHERE farm_id=? AND id=?",
                                     (farm_id,recipe_id)).fetchone()
            if recipe is None:
                raise ValueError("Recipe not found")
            if self.db.execute("SELECT 1 FROM feed_mix_batches WHERE farm_id=? AND code=?",
                               (farm_id,code)).fetchone():
                raise ValueError("Duplicate mix code")
            lines = self.db.execute("SELECT item_id,grams FROM feed_recipe_lines WHERE farm_id=? AND recipe_id=? ORDER BY item_id",
                                    (farm_id,recipe_id)).fetchall()
            quantities = [(r["item_id"],integer(r["grams"]*multiplier,1)) for r in lines]
            total_grams = integer(sum(q for _,q in quantities),1)
            if output_grams > total_grams:
                raise ValueError("Output exceeds recorded input mass")
            output_item = recipe["output_item_id"]
            prior = self.db.execute("SELECT MAX(issue_date) FROM feed_issues WHERE farm_id=? AND item_id=?",
                                    (farm_id,output_item)).fetchone()[0]
            if prior is not None and mix_date < prior:
                raise ValueError("Backdated production not supported")
            issues = [(item,self._issue_locked(farm_id,item,mix_date,q,"mix",code))
                      for item,q in quantities]
            cost = integer(sum(issue["cost_ugx"] for _,issue in issues))
            stock = self.stock(farm_id,output_item)
            integer(stock["quantity_grams"]+output_grams)
            integer(stock["value_ugx"]+cost)
            self.db.execute("""INSERT INTO feed_lots(id,farm_id,item_id,supplier_id,received_date,source,
                original_grams,remaining_grams,total_ugx,cost_remaining_ugx)
                VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (lot_id,farm_id,output_item,None,mix_date,"mix",output_grams,output_grams,cost,cost))
            self.db.execute("INSERT INTO feed_mix_batches VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (identifier,farm_id,recipe_id,code,mix_date,output_item,lot_id,multiplier,total_grams,output_grams,cost))
            self.db.executemany("INSERT INTO feed_mix_inputs VALUES (?,?,?,?)",
                [(farm_id,identifier,item,issue["id"]) for item,issue in issues])
        return {"id":identifier,"output_lot_id":lot_id,"input_grams":total_grams,
                "output_grams":output_grams,"loss_grams":total_grams-output_grams,"cost_ugx":cost}

    def batches(self, farm_id):
        self._farm(farm_id)
        return [dict(row) for row in self.db.execute(
            "SELECT *, input_grams-output_grams AS loss_grams FROM feed_mix_batches WHERE farm_id=? ORDER BY rowid",
            (farm_id,))]
