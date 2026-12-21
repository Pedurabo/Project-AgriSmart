package com.agrismart.app

import android.content.Context
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LivestockLifecycleTest {

    private lateinit var context: Context
    private lateinit var database: LivestockDatabase

    private val databaseName = "agrismart_local.db"

    @Before
    fun prepare() {
        val instrumentation =
            InstrumentationRegistry.getInstrumentation()

        val target = instrumentation.targetContext

        check(target.packageName == "com.agrismart.app.qa") {
            "Only the isolated AgriSmart QA target is allowed."
        }

        check(
            instrumentation.context.packageName ==
                "com.agrismart.app.qa.test"
        ) {
            "Unexpected instrumentation package."
        }

        val candidate = requireNotNull(target.applicationContext) {
            "QA application context is unavailable."
        }

        check(candidate.packageName == "com.agrismart.app.qa") {
            "Production database access is forbidden."
        }

        check(
            candidate.applicationInfo.dataDir ==
                target.applicationInfo.dataDir
        ) {
            "QA application storage identity mismatch."
        }

        context = candidate

        context.deleteDatabase(databaseName)

        database = LivestockDatabase(context)
        database.createFarm("Isolated lifecycle test")
    }

    @After
    fun cleanup() {
        if (::database.isInitialized) {
            database.close()
        }

        if (::context.isInitialized) {
            context.deleteDatabase(databaseName)
        }
    }

    private fun flock(): String {
        database.register(
            "TEST-CHICKENS",
            "chicken",
            "batch",
            "mixed",
            50
        )

        return database.animals().single().id
    }

    private fun reject(action: () -> Unit) {
        try {
            action()
            fail("Invalid transaction was accepted.")
        } catch (_: IllegalArgumentException) {
            // Expected rejection.
        }
    }

    @Test
    fun completePopulationLifecycle() {
        val id = flock()

        assertEquals(
            65,
            database.recordPopulationEvent(id, "birth", 15)
        )

        assertEquals(
            75,
            database.recordPopulationEvent(id, "purchase", 10)
        )

        assertEquals(
            55,
            database.recordPopulationEvent(id, "sale", 20)
        )

        assertEquals(
            50,
            database.recordPopulationEvent(id, "death", 5)
        )

        assertEquals(
            47,
            database.recordPopulationEvent(id, "slaughter", 3)
        )

        assertEquals(
            55,
            database.recordPopulationEvent(id, "arrival", 8)
        )

        assertEquals(
            50,
            database.recordPopulationEvent(id, "departure", 5)
        )

        assertEquals(
            52,
            database.recordPopulationEvent(
                id,
                "correction_in",
                2,
                reason = "Verified physical count"
            )
        )

        assertEquals(
            50,
            database.recordPopulationEvent(
                id,
                "correction_out",
                2,
                reason = "Verified physical recount"
            )
        )

        val history = database.populationHistory(id)

        assertEquals(10, history.size)
        assertEquals(50, history.sumOf { it.delta })
        assertEquals("registration", history.last().type)
    }

    @Test
    fun invalidTransactionsPreserveHistory() {
        val id = flock()

        reject {
            database.recordPopulationEvent(id, "sale", 51)
        }

        reject {
            database.recordPopulationEvent(id, "birth", 0)
        }

        reject {
            database.recordPopulationEvent(id, "birth", -1)
        }

        reject {
            database.recordPopulationEvent(
                id, "correction_in", 1
            )
        }

        reject {
            database.recordPopulationEvent(
                id, "registration", 1
            )
        }

        reject {
            database.recordPopulationEvent(
                id,
                "birth",
                1,
                eventAt = System.currentTimeMillis() + 86400000L
            )
        }

        val history = database.populationHistory(id)

        assertEquals(1, history.size)
        assertEquals(50, history.sumOf { it.delta })

        database.readableDatabase.rawQuery(
            "SELECT remaining_quantity FROM livestock WHERE id = ?",
            arrayOf(id)
        ).use {
            assertTrue(it.moveToFirst())
            assertEquals(50, it.getInt(0))
        }
    }

    @Test
    fun individualPopulationCannotExceedOne() {
        database.register(
            "TEST-PIG",
            "pig",
            "individual",
            "female",
            1
        )

        val id = database.animals().single().id

        reject {
            database.recordPopulationEvent(id, "birth", 1)
        }

        reject {
            database.recordPopulationEvent(
                id,
                "correction_in",
                1,
                reason = "Invalid increase"
            )
        }

        assertEquals(
            0,
            database.recordPopulationEvent(id, "sale", 1)
        )

        reject {
            database.recordPopulationEvent(id, "death", 1)
        }

        assertEquals(
            0,
            database.populationHistory(id).sumOf { it.delta }
        )
    }

    @Test
    fun populationPersistsAfterReopening() {
        val id = flock()

        database.recordPopulationEvent(
            id,
            "birth",
            15,
            notes = "Fifteen chicks hatched"
        )

        database.close()
        database = LivestockDatabase(context)

        val history = database.populationHistory(id)

        assertEquals(2, history.size)
        assertEquals(65, history.sumOf { it.delta })
        assertEquals(15, history.first().delta)

        assertEquals(
            "Fifteen chicks hatched",
            history.first().notes
        )

        database.readableDatabase.rawQuery(
            "SELECT initial_quantity, remaining_quantity FROM livestock WHERE id = ?",
            arrayOf(id)
        ).use {
            assertTrue(it.moveToFirst())
            assertEquals(50, it.getInt(0))
            assertEquals(65, it.getInt(1))
        }
    }

    @Test
    fun unknownLivestockIsRejected() {
        val id = flock()

        reject {
            database.recordPopulationEvent(
                "missing-id", "birth", 1
            )
        }

        assertTrue(
            database.populationHistory("missing-id").isEmpty()
        )

        assertEquals(
            1,
            database.populationHistory(id).size
        )
    }

    @Test
    fun databaseIntegrityAndForeignKeys() {
        flock()

        val db = database.readableDatabase

        assertEquals(3, db.version)

        db.rawQuery("PRAGMA integrity_check", null).use {
            assertTrue(it.moveToFirst())
            assertEquals("ok", it.getString(0))
        }

        db.rawQuery("PRAGMA foreign_key_check", null).use {
            assertTrue(!it.moveToFirst())
        }

        db.rawQuery("PRAGMA foreign_keys", null).use {
            assertTrue(it.moveToFirst())
            assertEquals(1, it.getInt(0))
        }
    }

    @Test
    fun batchGrowthPreservesOriginalRegistration() {
        val id = flock()

        assertEquals(
            150,
            database.recordPopulationEvent(id, "birth", 100)
        )

        database.readableDatabase.rawQuery(
            "SELECT initial_quantity, remaining_quantity FROM livestock WHERE id = ?",
            arrayOf(id)
        ).use {
            assertTrue(it.moveToFirst())
            assertEquals(50, it.getInt(0))
            assertEquals(150, it.getInt(1))
        }

        assertEquals(
            150,
            database.populationHistory(id).sumOf { it.delta }
        )
    }

    @Test
    fun failedLedgerInsertionRollsBackPopulation() {
        val id = flock()
        val db = database.writableDatabase

        db.execSQL(
            """
            CREATE TEMP TRIGGER reject_test_event
            BEFORE INSERT ON livestock_events
            BEGIN
                SELECT RAISE(ABORT, 'Injected test failure');
            END
            """.trimIndent()
        )

        try {
            try {
                database.recordPopulationEvent(id, "birth", 15)
                fail("Injected database failure was ignored.")
            } catch (_: android.database.sqlite.SQLiteException) {
                // Expected injected database failure.
            }
        } finally {
            db.execSQL("DROP TRIGGER IF EXISTS reject_test_event")
        }

        db.rawQuery(
            "SELECT remaining_quantity FROM livestock WHERE id = ?",
            arrayOf(id)
        ).use {
            assertTrue(it.moveToFirst())
            assertEquals(50, it.getInt(0))
        }

        assertEquals(
            1,
            database.populationHistory(id).size
        )
    }


    @Test
    fun migrateVersionOneToVersionThree() {
        verifyLegacyMigration(1, "pig")
    }

    @Test
    fun migrateVersionTwoToVersionThree() {
        verifyLegacyMigration(2, "chicken")
    }

    private fun verifyLegacyMigration(
        legacyVersion: Int,
        species: String
    ) {
        check(context.packageName == "com.agrismart.app.qa")
        check(legacyVersion in 1..2)

        database.close()

        check(context.deleteDatabase(databaseName)) {
            "Unable to reset isolated QA database."
        }

        val supportedSpecies = if (legacyVersion == 1) {
            "'pig','cattle','goat'"
        } else {
            "'pig','cattle','goat','chicken','sheep'," +
                "'duck','turkey','rabbit','goose'," +
                "'guinea_fowl','quail','other'"
        }

        context.openOrCreateDatabase(
            databaseName,
            Context.MODE_PRIVATE,
            null
        ).use { legacy ->

            legacy.setForeignKeyConstraintsEnabled(true)

            legacy.beginTransaction()

            try {
                legacy.execSQL(
                    """
                    CREATE TABLE farms (
                        id TEXT PRIMARY KEY NOT NULL,
                        name TEXT NOT NULL
                            CHECK(length(trim(name)) BETWEEN 1 AND 100)
                    )
                    """.trimIndent()
                )

                legacy.execSQL(
                    """
                    CREATE TABLE livestock (
                        id TEXT PRIMARY KEY NOT NULL,
                        farm_id TEXT NOT NULL,
                        code TEXT NOT NULL
                            CHECK(length(trim(code)) BETWEEN 1 AND 50),
                        species TEXT NOT NULL
                            CHECK(species IN ($supportedSpecies)),
                        registration_type TEXT NOT NULL
                            CHECK(registration_type IN ('individual','batch')),
                        sex TEXT NOT NULL
                            CHECK(sex IN ('male','female','unknown','mixed')),
                        initial_quantity INTEGER NOT NULL
                            CHECK(initial_quantity BETWEEN 1 AND 1000000),
                        remaining_quantity INTEGER NOT NULL
                            CHECK(remaining_quantity BETWEEN 0 AND initial_quantity),
                        created_at INTEGER NOT NULL,
                        UNIQUE(farm_id,code),
                        CHECK(registration_type = 'batch'
                            OR initial_quantity = 1),
                        CHECK(registration_type = 'batch'
                            OR sex <> 'mixed'),
                        FOREIGN KEY(farm_id) REFERENCES farms(id)
                            ON DELETE RESTRICT
                    )
                    """.trimIndent()
                )

                legacy.execSQL(
                    """
                    CREATE TABLE livestock_events (
                        id TEXT PRIMARY KEY NOT NULL,
                        livestock_id TEXT NOT NULL,
                        event_type TEXT NOT NULL
                            CHECK(event_type IN ('registration','sale','death')),
                        quantity INTEGER NOT NULL CHECK(quantity > 0),
                        created_at INTEGER NOT NULL,
                        FOREIGN KEY(livestock_id) REFERENCES livestock(id)
                            ON DELETE RESTRICT
                    )
                    """.trimIndent()
                )

                legacy.execSQL(
                    "CREATE INDEX livestock_farm_index ON livestock(farm_id)"
                )

                legacy.execSQL(
                    "INSERT INTO farms(id,name) VALUES(?,?)",
                    arrayOf<Any>("farm-test", "Migration test farm")
                )

                legacy.execSQL(
                    """
                    INSERT INTO livestock(
                        id,farm_id,code,species,
                        registration_type,sex,
                        initial_quantity,remaining_quantity,
                        created_at
                    ) VALUES(?,?,?,?,?,?,?,?,?)
                    """.trimIndent(),
                    arrayOf<Any>(
                        "animal-test",
                        "farm-test",
                        "LEGACY-001",
                        species,
                        "batch",
                        "mixed",
                        50,
                        37,
                        1000L
                    )
                )

                val events = listOf(
                    arrayOf<Any>(
                        "registration-1",
                        "animal-test",
                        "registration",
                        50,
                        1000L
                    ),
                    arrayOf<Any>(
                        "sale-1",
                        "animal-test",
                        "sale",
                        10,
                        2000L
                    ),
                    arrayOf<Any>(
                        "death-1",
                        "animal-test",
                        "death",
                        3,
                        3000L
                    )
                )

                events.forEach { values ->
                    legacy.execSQL(
                        """
                        INSERT INTO livestock_events(
                            id,livestock_id,event_type,
                            quantity,created_at
                        ) VALUES(?,?,?,?,?)
                        """.trimIndent(),
                        values
                    )
                }

                legacy.version = legacyVersion
                legacy.setTransactionSuccessful()
            } finally {
                legacy.endTransaction()
            }

            assertEquals(legacyVersion, legacy.version)
        }

        database = LivestockDatabase(context)

        val upgraded = database.writableDatabase

        assertEquals(3, upgraded.version)

        assertEquals(
            "Migration test farm",
            database.farmName()
        )

        val livestock = database.animals().single()

        assertEquals("animal-test", livestock.id)
        assertEquals("LEGACY-001", livestock.code)
        assertEquals(species, livestock.species)
        assertEquals("batch", livestock.type)
        assertEquals("mixed", livestock.sex)
        assertEquals(50, livestock.initial)
        assertEquals(37, livestock.remaining)
        assertEquals(37L, database.summary().total)

        val history = database.populationHistory(livestock.id)

        assertEquals(3, history.size)

        val byId = history.associateBy { it.id }

        assertEquals(
            setOf("registration-1", "sale-1", "death-1"),
            byId.keys
        )

        val registration = byId.getValue("registration-1")
        val sale = byId.getValue("sale-1")
        val death = byId.getValue("death-1")

        assertEquals("registration", registration.type)
        assertEquals(50, registration.quantity)
        assertEquals(50, registration.delta)
        assertEquals(1000L, registration.createdAt)
        assertEquals(1000L, registration.eventAt)

        assertEquals("sale", sale.type)
        assertEquals(10, sale.quantity)
        assertEquals(-10, sale.delta)
        assertEquals(2000L, sale.createdAt)
        assertEquals(2000L, sale.eventAt)

        assertEquals("death", death.type)
        assertEquals(3, death.quantity)
        assertEquals(-3, death.delta)
        assertEquals(3000L, death.createdAt)
        assertEquals(3000L, death.eventAt)

        assertEquals(37, history.sumOf { it.delta })

        history.forEach { event ->
            assertEquals("animal-test", event.livestockId)
            assertEquals("", event.reason)
            assertEquals("", event.notes)
        }

        upgraded.rawQuery(
            "PRAGMA foreign_key_check",
            null
        ).use { cursor ->
            assertTrue(!cursor.moveToFirst())
        }

        upgraded.rawQuery(
            "PRAGMA integrity_check",
            null
        ).use { cursor ->
            assertTrue(cursor.moveToFirst())
            assertEquals("ok", cursor.getString(0))
        }

        assertEquals(
            52,
            database.recordPopulationEvent(
                livestock.id,
                "birth",
                15
            )
        )

        database.close()
        database = LivestockDatabase(context)

        assertEquals(3, database.readableDatabase.version)
        assertEquals(52L, database.summary().total)
        assertEquals(50, database.animals().single().initial)
        assertEquals(52, database.animals().single().remaining)

        val reopenedHistory =
            database.populationHistory(livestock.id)

        assertEquals(4, reopenedHistory.size)
        assertEquals(52, reopenedHistory.sumOf { it.delta })

        assertTrue(
            reopenedHistory.any {
                it.type == "birth" && it.delta == 15
            }
        )
    }
}
