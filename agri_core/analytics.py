"""Farm-scoped descriptive production analytics."""

from agri_core.registry import LivestockRegistry


class FarmAnalytics:

    def __init__(self, db):
        self.db = db

    def reproduction(self, farm_id):

        population = LivestockRegistry(self.db).population(farm_id)

        result = {}

        for species in ("pig", "cattle", "goat"):

            result[species] = {
                "pregnancies": 0,
                "active": 0,
                "delivered": 0,
                "ended": 0,
                "live_births": 0,
                "stillbirths": 0,
                "birth_records": 0,
            }

        rows = self.db.execute(
            """
            SELECT
                l.species,
                p.status,
                COUNT(*) AS quantity
            FROM pregnancies p
            JOIN livestock l
              ON l.id = p.dam_id
             AND l.farm_id = p.farm_id
            WHERE p.farm_id = ?
            GROUP BY l.species, p.status
            """,
            (farm_id,),
        )

        for row in rows:

            species = result[row["species"]]

            species["pregnancies"] += row["quantity"]
            species[row["status"]] = row["quantity"]

        rows = self.db.execute(
            """
            SELECT
                l.species,
                COUNT(*) AS birth_records,
                SUM(b.live_quantity) AS live_births,
                SUM(b.stillborn_quantity) AS stillbirths
            FROM births b
            JOIN pregnancies p ON p.id = b.pregnancy_id
            JOIN livestock l
              ON l.id = p.dam_id
             AND l.farm_id = p.farm_id
            WHERE p.farm_id = ?
            GROUP BY l.species
            """,
            (farm_id,),
        )

        for row in rows:

            species = result[row["species"]]

            for key in (
                "birth_records",
                "live_births",
                "stillbirths",
            ):
                species[key] = row[key]

        lifecycle = {}

        for species in ("pig", "cattle", "goat"):

            arrivals = self.db.execute(
                """
                SELECT COALESCE(SUM(e.quantity), 0)
                FROM livestock_events e
                JOIN livestock l ON l.id = e.livestock_id
                WHERE l.farm_id = ?
                  AND l.species = ?
                  AND e.event_type = 'registration'
                  AND NOT EXISTS (
                      SELECT 1
                      FROM livestock_transfers t
                      WHERE t.individual_id = l.id
                        AND t.farm_id = l.farm_id
                  )
                """,
                (farm_id, species),
            ).fetchone()[0]

            transfers = self.db.execute(
                """
                SELECT COUNT(*)
                FROM livestock_transfers t
                JOIN livestock l
                  ON l.id = t.source_batch_id
                 AND l.farm_id = t.farm_id
                WHERE t.farm_id = ?
                  AND l.species = ?
                """,
                (farm_id, species),
            ).fetchone()[0]

            lifecycle[species] = {
                "registered_arrivals": arrivals,
                "individual_transfers": transfers,
                "current_population": population[species],
            }

        return {
            "farm_id": farm_id,
            "period": "all_recorded_history",
            "population": population,
            "reproduction": result,
            "lifecycle": lifecycle,
            "analysis_type": "descriptive",
        }