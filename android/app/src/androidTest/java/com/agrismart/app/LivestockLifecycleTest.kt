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

        assertEquals(6, db.version)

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
    fun migrateVersionOneToVersionSix() {
        verifyLegacyMigration(1, "pig")
    }

    @Test
    fun migrateVersionTwoToVersionSix() {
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

        assertEquals(6, upgraded.version)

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

        assertEquals(6, database.readableDatabase.version)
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


    @Test
    fun financialSaleWithPartialPayment() {
        val id = flock()

        val sale = database.recordTrade(
            "sale-001", id, "sale", 4,
            200000L, 500000L
        )

        assertEquals(800000L, sale.totalUgx)
        assertEquals(300000L, sale.outstandingUgx)

        assertEquals(
            LivestockPaymentStatus.PARTIALLY_PAID,
            sale.paymentStatus
        )

        assertEquals(46, database.animals().single().remaining)
        assertEquals(2, database.populationHistory(id).size)
        assertEquals(1, database.financialTransactions().size)
    }

    @Test
    fun financialPurchaseWithFullPayment() {
        val id = flock()

        val purchase = database.recordTrade(
            "purchase-001", id, "purchase", 10,
            30000L, 300000L
        )

        assertEquals(300000L, purchase.totalUgx)
        assertEquals(0L, purchase.outstandingUgx)

        assertEquals(
            LivestockPaymentStatus.PAID,
            purchase.paymentStatus
        )

        assertEquals(60L, database.summary().total)
    }

    @Test
    fun unpaidSaleCreatesOutstandingBalance() {
        val id = flock()

        val sale = database.recordTrade(
            "unpaid-001", id, "sale", 2,
            150000L, 0L
        )

        assertEquals(300000L, sale.outstandingUgx)

        assertEquals(
            LivestockPaymentStatus.UNPAID,
            sale.paymentStatus
        )

        assertEquals(
            300000L,
            database.financialSummary().receivableUgx
        )
    }

    @Test
    fun financialDuplicateSubmissionIsIdempotent() {
        val id = flock()

        val first = database.recordTrade(
            "duplicate-001", id, "sale", 5,
            20000L, 100000L
        )

        val second = database.recordTrade(
            "duplicate-001", id, "sale", 5,
            20000L, 100000L
        )

        assertEquals(first, second)
        assertEquals(45L, database.summary().total)
        assertEquals(1, database.financialTransactions().size)
        assertEquals(2, database.populationHistory(id).size)
    }

    @Test
    fun conflictingFinancialRequestIsRejected() {
        val id = flock()

        database.recordTrade(
            "duplicate-002", id, "sale", 5,
            20000L, 100000L
        )

        reject {
            database.recordTrade(
                "duplicate-002", id, "sale", 6,
                20000L, 100000L
            )
        }

        assertEquals(45L, database.summary().total)
        assertEquals(1, database.financialTransactions().size)
    }

    @Test
    fun invalidFinancialAmountsPreserveStock() {
        val id = flock()

        reject {
            database.recordTrade(
                "invalid-1", id, "sale", 1,
                0L, 0L
            )
        }

        reject {
            database.recordTrade(
                "invalid-2", id, "sale", 1,
                10000L, 10001L
            )
        }

        reject {
            database.recordTrade(
                "invalid-3", id, "sale", 1,
                10000L, -1L
            )
        }

        reject {
            database.recordTrade(
                "invalid-4", id, "sale", 2,
                Long.MAX_VALUE, 0L
            )
        }

        reject {
            database.recordTrade(
                "invalid-5", id, "sale", 0,
                10000L, 0L
            )
        }

        reject {
            database.recordTrade(
                "invalid-6", id, "death", 1,
                10000L, 0L
            )
        }

        assertEquals(50L, database.summary().total)
        assertTrue(database.financialTransactions().isEmpty())
        assertEquals(1, database.populationHistory(id).size)
    }

    @Test
    fun insufficientStockRejectsFinancialSale() {
        val id = flock()

        reject {
            database.recordTrade(
                "oversell-001", id, "sale", 51,
                10000L, 0L
            )
        }

        assertEquals(50L, database.summary().total)
        assertTrue(database.financialTransactions().isEmpty())
        assertEquals(1, database.populationHistory(id).size)
    }

    @Test
    fun failedFinancialInsertRollsBackStockAndHistory() {
        val id = flock()
        val db = database.writableDatabase

        db.execSQL("""
            CREATE TEMP TRIGGER reject_test_trade
            BEFORE INSERT ON livestock_trades
            BEGIN
                SELECT RAISE(ABORT, 'Injected financial failure');
            END
        """.trimIndent())

        try {
            try {
                database.recordTrade(
                    "rollback-001", id, "sale", 5,
                    20000L, 50000L
                )

                fail("Financial failure was ignored.")
            } catch (_: android.database.sqlite.SQLiteException) {
                // Expected failure.
            }
        } finally {
            db.execSQL(
                "DROP TRIGGER IF EXISTS reject_test_trade"
            )
        }

        assertEquals(50L, database.summary().total)
        assertEquals(1, database.populationHistory(id).size)
        assertTrue(database.financialTransactions().isEmpty())
    }

    @Test
    fun financialRecordsPersistAfterReopening() {
        val id = flock()

        val original = database.recordTrade(
            "persistent-001", id, "sale", 4,
            200000L, 500000L
        )

        database.close()

        database = LivestockDatabase(context)

        val restored = database.financialTransactions().single()

        assertEquals(original, restored)
        assertEquals(46L, database.summary().total)
        assertEquals(300000L, restored.outstandingUgx)
        assertEquals(6, database.readableDatabase.version)
    }

    @Test
    fun financialSummaryReconcilesCashAndBalances() {
        val id = flock()

        database.recordTrade(
            "summary-sale", id, "sale", 4,
            200000L, 500000L
        )

        database.recordTrade(
            "summary-purchase", id, "purchase", 2,
            100000L, 150000L
        )

        val result = database.financialSummary()

        assertEquals(800000L, result.salesUgx)
        assertEquals(200000L, result.purchasesUgx)
        assertEquals(500000L, result.receivedUgx)
        assertEquals(150000L, result.paidUgx)
        assertEquals(300000L, result.receivableUgx)
        assertEquals(50000L, result.payableUgx)
        assertEquals(350000L, result.netCashFlowUgx)
        assertEquals(48L, database.summary().total)
    }

    @Test
    fun databaseRejectsFinancialRecordModification() {
        val id = flock()

        val original = database.recordTrade(
            "protected-001", id, "sale", 2,
            50000L, 50000L
        )

        val db = database.writableDatabase

        try {
            db.execSQL(
                "UPDATE livestock_trades SET paid_ugx = 0"
            )
            fail("Financial update was permitted.")
        } catch (_: android.database.sqlite.SQLiteException) {
            // Expected rejection.
        }

        try {
            db.execSQL(
                "DELETE FROM livestock_trades"
            )
            fail("Financial deletion was permitted.")
        } catch (_: android.database.sqlite.SQLiteException) {
            // Expected rejection.
        }

        try {
            db.execSQL(
                "UPDATE livestock_events SET quantity = 999 WHERE id = ?",
                arrayOf<Any>(original.eventId)
            )
            fail("Linked event update was permitted.")
        } catch (_: android.database.sqlite.SQLiteException) {
            // Expected rejection.
        }

        assertEquals(
            original,
            database.financialTransactions().single()
        )

        assertEquals(48L, database.summary().total)
    }

    @Test
    fun migrateVersionThreeToVersionSix() {
        val id = flock()

        database.recordPopulationEvent(
            id, "sale", 5
        )

        database.recordPopulationEvent(
            id, "death", 2
        )

        val originalHistory = database.populationHistory(id)
        val originalAnimal = database.animals().single()

        val db = database.writableDatabase

        db.execSQL("DROP TRIGGER protect_financial_event_update")
        db.execSQL("DROP TRIGGER protect_financial_event_delete")
        db.execSQL("DROP TRIGGER protect_financial_event_replace")
        db.execSQL("DROP TABLE trade_contacts")
        db.execSQL("DROP TABLE farm_contacts")
        db.execSQL("DROP TABLE livestock_trades")
        db.execSQL("DROP TABLE farm_selection")

        db.version = 3

        database.close()

        database = LivestockDatabase(context)

        assertEquals(6, database.readableDatabase.version)
        assertEquals(originalAnimal, database.animals().single())
        assertEquals(originalHistory, database.populationHistory(id))
        assertEquals(43L, database.summary().total)
        assertTrue(database.financialTransactions().isEmpty())

        database.recordTrade(
            "post-migration-001", id, "sale", 3,
            50000L, 150000L
        )

        assertEquals(40L, database.summary().total)
        assertEquals(1, database.financialTransactions().size)

        database.readableDatabase.rawQuery(
            "PRAGMA foreign_key_check", null
        ).use {
            assertTrue(!it.moveToFirst())
        }
    }


    @Test
    fun additionalFarmPreservesOriginalFarm() {
        val first = requireNotNull(database.activeFarmId())
        flock()

        database.createFarm("Second farm")

        assertEquals(2, database.availableFarms().size)
        assertEquals(0L, database.summary().total)

        database.switchFarm(first)

        assertEquals(50L, database.summary().total)
    }

    @Test
    fun selectedFarmSurvivesRestart() {
        database.createFarm("Poultry farm")
        val id = database.activeFarmId()

        database.close()
        database = LivestockDatabase(context)

        assertEquals(id, database.activeFarmId())
        assertEquals("Poultry farm", database.farmName())
    }

    @Test
    fun farmRenamePreservesLivestock() {
        val id = requireNotNull(database.activeFarmId())
        val animal = flock()

        database.renameFarm(id, "Mbale Main Farm")

        assertEquals("Mbale Main Farm", database.farmName())
        assertEquals(animal, database.animals().single().id)
        assertEquals(50L, database.summary().total)
    }

    @Test
    fun duplicateFarmNamesRejected() {
        database.createFarm("Poultry Farm")

        reject {
            database.createFarm(" poultry farm ")
        }

        reject {
            database.createFarm(" ")
        }

        assertEquals(2, database.availableFarms().size)
    }

    @Test
    fun livestockCodesRemainFarmScoped() {
        val first = flock()

        database.createFarm("Other farm")

        val second = flock()

        assertTrue(first != second)
        assertEquals(1, database.animals().size)
        assertEquals(50L, database.summary().total)
    }

    @Test
    fun crossFarmMovementsRejected() {
        val original = requireNotNull(database.activeFarmId())
        val animal = flock()

        database.createFarm("Different farm")

        reject {
            database.recordPopulationEvent(
                animal, "sale", 2
            )
        }

        assertTrue(database.populationHistory(animal).isEmpty())

        database.switchFarm(original)

        assertEquals(50L, database.summary().total)
    }

    @Test
    fun financialRecordsRemainFarmScoped() {
        val original = requireNotNull(database.activeFarmId())
        val animal = flock()

        database.recordTrade(
            "farm-one-sale", animal,
            "sale", 4, 200000L, 500000L
        )

        database.createFarm("Second trading farm")

        assertTrue(database.financialTransactions().isEmpty())

        reject {
            database.recordTrade(
                "cross-farm", animal,
                "sale", 1, 10000L, 10000L
            )
        }

        val other = flock()

        database.recordTrade(
            "farm-two-purchase", other,
            "purchase", 2, 50000L, 50000L
        )

        assertEquals(52L, database.summary().total)
        assertEquals(0L, database.financialSummary().salesUgx)

        database.switchFarm(original)

        assertEquals(46L, database.summary().total)
        assertEquals(800000L, database.financialSummary().salesUgx)
        assertEquals(300000L, database.financialSummary().receivableUgx)
        assertEquals(0L, database.financialSummary().purchasesUgx)
    }

    @Test
    fun invalidFarmSelectionDoesNotChangeActiveFarm() {
        val original = database.activeFarmId()

        reject {
            database.switchFarm("missing-farm")
        }

        assertEquals(original, database.activeFarmId())

        assertEquals(
            1,
            database.availableFarms().count { it.active }
        )
    }

    @Test
    fun migrateVersionFourToVersionSix() {
        val original = database.activeFarmId()
        val animal = flock()

        val trade = database.recordTrade(
            "migration-sale", animal,
            "sale", 4, 200000L, 500000L
        )

        val history = database.populationHistory(animal)

        val db = database.writableDatabase

        db.execSQL("DROP TABLE trade_contacts")
        db.execSQL("DROP TABLE farm_contacts")
        db.execSQL("DROP TABLE farm_selection")
        db.version = 4

        database.close()

        database = LivestockDatabase(context)

        assertEquals(6, database.readableDatabase.version)
        assertEquals(original, database.activeFarmId())
        assertEquals(history, database.populationHistory(animal))
        assertEquals(trade, database.financialTransactions().single())
        assertEquals(46L, database.summary().total)

        database.createFarm("New workspace")

        assertEquals(0L, database.summary().total)
        assertTrue(database.financialTransactions().isEmpty())

        database.switchFarm(requireNotNull(original))

        assertEquals(46L, database.summary().total)
    }


    @Test
    fun customerRegistrationPersists() {
        val id = database.createContact(
            "customer",
            "Example Customer",
            "0700000000",
            "Mbale"
        )

        database.close()
        database = LivestockDatabase(context)

        val customer = database.contacts().single()

        assertEquals(id, customer.id)
        assertEquals("Example Customer", customer.name)
        assertEquals("customer", customer.role)
        assertEquals("0700000000", customer.phone)
        assertEquals("Mbale", customer.location)
    }

    @Test
    fun supplierRegistrationWorks() {
        val id = database.createContact(
            "supplier",
            "Example Supplier"
        )

        val supplier = database.contacts().single()

        assertEquals(id, supplier.id)
        assertEquals("supplier", supplier.role)
        assertEquals("", supplier.phone)
        assertEquals(0L, database.contactOutstanding(id))
    }

    @Test
    fun invalidContactDetailsRejected() {
        reject {
            database.createContact("customer", " ")
        }

        reject {
            database.createContact("other", "Example")
        }

        reject {
            database.createContact(
                "supplier", "Example", "invalid"
            )
        }

        assertTrue(database.contacts().isEmpty())
    }

    @Test
    fun customerSaleCalculatesReceivable() {
        val animal = flock()

        val customer = database.createContact(
            "customer", "Buyer"
        )

        database.recordTrade(
            "customer-sale",
            animal,
            "sale",
            4,
            200000L,
            500000L,
            customer
        )

        assertEquals(
            300000L,
            database.contactOutstanding(customer)
        )

        assertEquals(
            1,
            database.contactTransactions(customer).size
        )

        assertEquals(46L, database.summary().total)
    }

    @Test
    fun supplierPurchaseCalculatesPayable() {
        val animal = flock()

        val supplier = database.createContact(
            "supplier", "Supplier"
        )

        database.recordTrade(
            "supplier-purchase",
            animal,
            "purchase",
            2,
            100000L,
            150000L,
            supplier
        )

        assertEquals(
            50000L,
            database.contactOutstanding(supplier)
        )

        assertEquals(52L, database.summary().total)
    }

    @Test
    fun wrongContactRoleRollsBackEntireTransaction() {
        val animal = flock()

        val supplier = database.createContact(
            "supplier", "Supplier"
        )

        reject {
            database.recordTrade(
                "incorrect-role",
                animal,
                "sale",
                5,
                10000L,
                0L,
                supplier
            )
        }

        assertEquals(50L, database.summary().total)
        assertEquals(1, database.populationHistory(animal).size)
        assertTrue(database.financialTransactions().isEmpty())
    }

    @Test
    fun crossFarmContactsCannotBeUsed() {
        val customer = database.createContact(
            "customer", "First farm customer"
        )

        database.createFarm("Separate farm")

        val animal = flock()

        assertTrue(database.contacts().isEmpty())

        reject {
            database.recordTrade(
                "cross-farm-contact",
                animal,
                "sale",
                1,
                20000L,
                0L,
                customer
            )
        }

        assertEquals(50L, database.summary().total)
        assertTrue(database.financialTransactions().isEmpty())
        assertTrue(database.contactTransactions(customer).isEmpty())
    }

    @Test
    fun customerDuplicateRequestDoesNotDoubleCharge() {
        val animal = flock()

        val customer = database.createContact(
            "customer", "Buyer"
        )

        repeat(2) {
            database.recordTrade(
                "same-customer-request",
                animal,
                "sale",
                2,
                100000L,
                50000L,
                customer
            )
        }

        assertEquals(48L, database.summary().total)

        assertEquals(
            150000L,
            database.contactOutstanding(customer)
        )

        assertEquals(
            1,
            database.contactTransactions(customer).size
        )
    }

    @Test
    fun customerIdentityCannotChangeOnRetry() {
        val animal = flock()

        val first = database.createContact(
            "customer", "First customer"
        )

        val second = database.createContact(
            "customer", "Second customer"
        )

        database.recordTrade(
            "contact-retry",
            animal,
            "sale",
            1,
            100000L,
            0L,
            first
        )

        reject {
            database.recordTrade(
                "contact-retry",
                animal,
                "sale",
                1,
                100000L,
                0L,
                second
            )
        }

        assertEquals(100000L, database.contactOutstanding(first))
        assertEquals(0L, database.contactOutstanding(second))
        assertEquals(49L, database.summary().total)
    }

    @Test
    fun contactBalancesAccumulateCorrectly() {
        val animal = flock()

        val customer = database.createContact(
            "customer", "Repeat buyer"
        )

        database.recordTrade(
            "repeat-1", animal, "sale",
            2, 100000L, 50000L, customer
        )

        database.recordTrade(
            "repeat-2", animal, "sale",
            3, 100000L, 200000L, customer
        )

        assertEquals(
            250000L,
            database.contactOutstanding(customer)
        )

        assertEquals(
            2,
            database.contactTransactions(customer).size
        )
    }

    @Test
    fun databaseRejectsIncorrectContactLink() {
        val animal = flock()

        val supplier = database.createContact(
            "supplier", "Wrong role"
        )

        val trade = database.recordTrade(
            "direct-link",
            animal,
            "sale",
            1,
            10000L,
            0L
        )

        try {
            database.writableDatabase.execSQL(
                """
                INSERT INTO trade_contacts(event_id,contact_id)
                VALUES(?,?)
                """.trimIndent(),
                arrayOf<Any>(trade.eventId, supplier)
            )

            fail("Incorrect contact association was accepted.")
        } catch (_: android.database.sqlite.SQLiteException) {
            // Expected database-level rejection.
        }

        assertTrue(database.contactTradeLinks().isEmpty())
    }

    @Test
    fun migrateVersionFiveToVersionSix() {
        val animal = flock()

        val originalFarm = database.activeFarmId()

        val originalTrade = database.recordTrade(
            "existing-v5-trade",
            animal,
            "sale",
            4,
            200000L,
            500000L
        )

        val originalHistory = database.populationHistory(animal)

        val db = database.writableDatabase

        db.execSQL("DROP TABLE trade_contacts")
        db.execSQL("DROP TABLE farm_contacts")
        db.version = 5

        database.close()
        database = LivestockDatabase(context)

        assertEquals(6, database.readableDatabase.version)
        assertEquals(originalFarm, database.activeFarmId())
        assertEquals(46L, database.summary().total)
        assertEquals(originalHistory, database.populationHistory(animal))

        assertEquals(
            originalTrade,
            database.financialTransactions().single()
        )

        assertTrue(database.contacts().isEmpty())
        assertTrue(database.contactTradeLinks().isEmpty())

        assertEquals(
            300000L,
            database.financialSummary().receivableUgx
        )

        database.readableDatabase.rawQuery(
            "PRAGMA foreign_key_check", null
        ).use {
            assertTrue(!it.moveToFirst())
        }
    }
}
