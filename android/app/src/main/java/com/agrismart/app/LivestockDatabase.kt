package com.agrismart.app

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import java.util.UUID

internal data class FarmSummary(
    val name: String?,
    val total: Long
)

internal data class LocalLivestock(
    val id: String,
    val code: String,
    val species: String,
    val type: String,
    val sex: String,
    val initial: Int,
    val remaining: Int
)

internal data class LocalLivestockEvent(
    val id: String,
    val livestockId: String,
    val type: String,
    val quantity: Int,
    val delta: Int,
    val eventAt: Long,
    val createdAt: Long,
    val reason: String,
    val notes: String
)

internal class LivestockDatabase(context: Context) :
    SQLiteOpenHelper(
        context.applicationContext,
        "agrismart_local.db",
        null,
        7
    ) {

    override fun onConfigure(db: SQLiteDatabase) {
        db.setForeignKeyConstraintsEnabled(true)
    }

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL("""
            CREATE TABLE farms (
                id TEXT PRIMARY KEY NOT NULL,
                name TEXT NOT NULL
                    CHECK(length(trim(name)) BETWEEN 1 AND 100)
            )
        """.trimIndent())

        createLivestockTables(db)
        createFinanceTables(db)
        createFarmSelection(db)
        createContactTables(db)
        createPaymentTables(db)
    }

    private fun countRows(
        db: SQLiteDatabase,
        table: String
    ): Long =
        db.rawQuery(
            "SELECT COUNT(*) FROM $table",
            null
        ).use {
            check(it.moveToFirst())
            it.getLong(0)
        }

    private fun createLivestockTables(db: SQLiteDatabase) {

        db.execSQL("""
            CREATE TABLE livestock (
                id TEXT PRIMARY KEY NOT NULL,
                farm_id TEXT NOT NULL,
                code TEXT NOT NULL
                    CHECK(length(trim(code)) BETWEEN 1 AND 50),
                species TEXT NOT NULL
                    CHECK(species IN ('pig','cattle','goat','chicken','sheep','duck','turkey','rabbit','goose','guinea_fowl','quail','other')),
                registration_type TEXT NOT NULL
                    CHECK(registration_type IN ('individual','batch')),
                sex TEXT NOT NULL
                    CHECK(sex IN ('male','female','unknown','mixed')),
                initial_quantity INTEGER NOT NULL
                    CHECK(initial_quantity BETWEEN 1 AND 1000000),
                remaining_quantity INTEGER NOT NULL
                    CHECK(remaining_quantity BETWEEN 0 AND 1000000),
                created_at INTEGER NOT NULL,
                UNIQUE(farm_id,code),
                CHECK(registration_type = 'batch'
                    OR remaining_quantity BETWEEN 0 AND 1),
                CHECK(registration_type = 'batch'
                    OR initial_quantity = 1),
                CHECK(registration_type = 'batch'
                    OR sex <> 'mixed'),
                FOREIGN KEY(farm_id) REFERENCES farms(id)
                    ON DELETE RESTRICT
            )
        """.trimIndent())

        db.execSQL("""
            CREATE TABLE livestock_events (
                id TEXT PRIMARY KEY NOT NULL,
                livestock_id TEXT NOT NULL,
                event_type TEXT NOT NULL
                    CHECK(event_type IN (
                        'registration','birth','purchase',
                        'sale','death','slaughter',
                        'arrival','departure',
                        'correction_in','correction_out'
                    )),
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                created_at INTEGER NOT NULL,
                event_at INTEGER NOT NULL,
                population_delta INTEGER NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                CHECK(length(reason) <= 250),
                CHECK(length(notes) <= 2000),
                CHECK(
                    (event_type IN (
                        'registration','birth','purchase',
                        'arrival','correction_in'
                    ) AND population_delta = quantity)
                    OR
                    (event_type IN (
                        'sale','death','slaughter',
                        'departure','correction_out'
                    ) AND population_delta = -quantity)
                ),
                CHECK(
                    event_type NOT IN (
                        'correction_in','correction_out'
                    ) OR length(trim(reason)) > 0
                ),
                FOREIGN KEY(livestock_id) REFERENCES livestock(id)
                    ON DELETE RESTRICT
            )
        """.trimIndent())

        db.execSQL("""
            CREATE INDEX livestock_farm_index
            ON livestock(farm_id)
        """.trimIndent())
    }

    override fun onUpgrade(
        db: SQLiteDatabase,
        oldVersion: Int,
        newVersion: Int
    ) {
        if (oldVersion !in 1..6 || newVersion != 7) {
            error("Unsupported local database migration")
        }

        if (oldVersion < 3) {
            migrateLegacyLivestock(db)
        }

        if (oldVersion < 4) {
            createFinanceTables(db)
        }

        if (oldVersion < 5) {
            createFarmSelection(db)
        }

        if (oldVersion < 6) {
            createContactTables(db)
        }

        createPaymentTables(db)

        db.rawQuery("PRAGMA foreign_key_check", null).use {
            check(!it.moveToFirst()) {
                "Financial migration foreign key failure"
            }
        }
    }

    private fun migrateLegacyLivestock(db: SQLiteDatabase) {
        val livestockCount = countRows(db, "livestock")
        val eventCount = countRows(db, "livestock_events")
        val farmCount = countRows(db, "farms")

        db.execSQL("""
            CREATE TEMP TABLE migration_livestock AS
            SELECT * FROM livestock
        """.trimIndent())

        db.execSQL("""
            CREATE TEMP TABLE migration_events AS
            SELECT * FROM livestock_events
        """.trimIndent())

        db.execSQL("DROP TABLE livestock_events")
        db.execSQL("DROP TABLE livestock")

        createLivestockTables(db)

        db.execSQL("""
            INSERT INTO livestock (
                id, farm_id, code, species,
                registration_type, sex,
                initial_quantity, remaining_quantity,
                created_at
            )
            SELECT id, farm_id, code, species,
                   registration_type, sex,
                   initial_quantity, remaining_quantity,
                   created_at
            FROM migration_livestock
        """.trimIndent())

        db.execSQL("""
            INSERT INTO livestock_events (
                id, livestock_id, event_type,
                quantity, created_at, event_at,
                population_delta, reason, notes
            )
            SELECT id, livestock_id, event_type,
                   quantity, created_at, created_at,
                   CASE
                       WHEN event_type = 'registration'
                       THEN quantity
                       ELSE -quantity
                   END,
                   '', ''
            FROM migration_events
        """.trimIndent())

        check(countRows(db, "livestock") == livestockCount)
        check(countRows(db, "livestock_events") == eventCount)
        check(countRows(db, "farms") == farmCount)

        db.rawQuery(
            """
            SELECT * FROM migration_livestock
            EXCEPT
            SELECT * FROM livestock
            """.trimIndent(),
            null
        ).use {
            check(!it.moveToFirst()) {
                "Livestock migration data mismatch"
            }
        }

        db.rawQuery(
            """
            SELECT id, livestock_id, event_type,
                   quantity, created_at
            FROM migration_events
            EXCEPT
            SELECT id, livestock_id, event_type,
                   quantity, created_at
            FROM livestock_events
            """.trimIndent(),
            null
        ).use {
            check(!it.moveToFirst()) {
                "Livestock event migration data mismatch"
            }
        }

        db.rawQuery("PRAGMA foreign_key_check", null).use {
            check(!it.moveToFirst()) {
                "Database foreign key validation failed"
            }
        }

        db.execSQL("DROP TABLE migration_events")
        db.execSQL("DROP TABLE migration_livestock")
    }

    private fun createPaymentTables(db: SQLiteDatabase) {
        db.execSQL("""
            CREATE TABLE trade_payments (
                request_id TEXT PRIMARY KEY NOT NULL
                    CHECK(length(trim(request_id)) BETWEEN 1 AND 100),

                event_id TEXT NOT NULL,

                amount_ugx INTEGER NOT NULL
                    CHECK(
                        typeof(amount_ugx) = 'integer'
                        AND amount_ugx > 0
                    ),

                payment_at INTEGER NOT NULL
                    CHECK(
                        typeof(payment_at) = 'integer'
                        AND payment_at > 0
                    ),

                created_at INTEGER NOT NULL
                    CHECK(
                        typeof(created_at) = 'integer'
                        AND created_at >= payment_at
                    ),

                reference TEXT NOT NULL DEFAULT ''
                    CHECK(length(reference) <= 100),

                notes TEXT NOT NULL DEFAULT ''
                    CHECK(length(notes) <= 2000),

                FOREIGN KEY(event_id)
                    REFERENCES livestock_trades(event_id)
                    ON DELETE RESTRICT
            )
        """.trimIndent())

        db.execSQL("""
            CREATE INDEX trade_payments_event_index
            ON trade_payments(event_id, payment_at)
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER validate_trade_payment
            BEFORE INSERT ON trade_payments
            BEGIN
                SELECT CASE WHEN NOT EXISTS (
                    SELECT 1
                    FROM livestock_trades t
                    JOIN livestock_events e
                        ON e.id = t.event_id
                    WHERE t.event_id = NEW.event_id
                    AND e.event_type IN ('sale','purchase')
                    AND NEW.payment_at >= e.event_at
                    AND NEW.amount_ugx <= (
                        t.unit_ugx * e.quantity
                        - t.paid_ugx
                        - COALESCE((
                            SELECT SUM(p.amount_ugx)
                            FROM trade_payments p
                            WHERE p.event_id = t.event_id
                        ), 0)
                    )
                )
                THEN RAISE(ABORT, 'Invalid or excessive payment')
                END;
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_payment_duplicate
            BEFORE INSERT ON trade_payments
            WHEN EXISTS (
                SELECT 1
                FROM trade_payments
                WHERE request_id = NEW.request_id
            )
            BEGIN
                SELECT RAISE(ABORT, 'Duplicate payment identifier');
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_payment_update
            BEFORE UPDATE ON trade_payments
            BEGIN
                SELECT RAISE(ABORT, 'Payment records are immutable');
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_payment_delete
            BEFORE DELETE ON trade_payments
            BEGIN
                SELECT RAISE(ABORT, 'Payment records cannot be deleted');
            END
        """.trimIndent())
    }

    private fun createFinanceTables(db: SQLiteDatabase) {
        db.execSQL("""
            CREATE TABLE livestock_trades (
                request_id TEXT PRIMARY KEY NOT NULL
                    CHECK(length(trim(request_id)) BETWEEN 1 AND 100),

                event_id TEXT NOT NULL UNIQUE,

                unit_ugx INTEGER NOT NULL
                    CHECK(
                        typeof(unit_ugx) = 'integer'
                        AND unit_ugx > 0
                    ),

                paid_ugx INTEGER NOT NULL
                    CHECK(
                        typeof(paid_ugx) = 'integer'
                        AND paid_ugx >= 0
                    ),

                FOREIGN KEY(event_id)
                    REFERENCES livestock_events(id)
                    ON DELETE RESTRICT
            )
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER validate_trade
            BEFORE INSERT ON livestock_trades
            BEGIN
                SELECT CASE WHEN NOT EXISTS (
                    SELECT 1
                    FROM livestock_events e
                    WHERE e.id = NEW.event_id
                    AND e.event_type IN ('sale','purchase')
                    AND typeof(e.quantity) = 'integer'
                    AND e.quantity BETWEEN 1 AND 1000000
                    AND NEW.unit_ugx <=
                        9223372036854775807 / e.quantity
                    AND NEW.paid_ugx <=
                        NEW.unit_ugx * e.quantity
                )
                THEN RAISE(ABORT, 'Invalid financial transaction')
                END;
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_trade_duplicate
            BEFORE INSERT ON livestock_trades
            WHEN EXISTS (
                SELECT 1 FROM livestock_trades
                WHERE request_id = NEW.request_id
                   OR event_id = NEW.event_id
            )
            BEGIN
                SELECT RAISE(ABORT, 'Duplicate financial transaction');
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_trade_update
            BEFORE UPDATE ON livestock_trades
            BEGIN
                SELECT RAISE(ABORT, 'Financial records are immutable');
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_trade_delete
            BEFORE DELETE ON livestock_trades
            BEGIN
                SELECT RAISE(ABORT, 'Financial records cannot be deleted');
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_financial_event_update
            BEFORE UPDATE ON livestock_events
            WHEN EXISTS (
                SELECT 1 FROM livestock_trades
                WHERE event_id = OLD.id
            )
            BEGIN
                SELECT RAISE(ABORT, 'Financial event is immutable');
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_financial_event_delete
            BEFORE DELETE ON livestock_events
            WHEN EXISTS (
                SELECT 1 FROM livestock_trades
                WHERE event_id = OLD.id
            )
            BEGIN
                SELECT RAISE(ABORT, 'Financial event cannot be deleted');
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_financial_event_replace
            BEFORE INSERT ON livestock_events
            WHEN EXISTS (
                SELECT 1 FROM livestock_trades
                WHERE event_id = NEW.id
            )
            BEGIN
                SELECT RAISE(ABORT, 'Financial event cannot be replaced');
            END
        """.trimIndent())
    }

    private fun createContactTables(db: SQLiteDatabase) {
        db.execSQL("""
            CREATE TABLE farm_contacts (
                id TEXT PRIMARY KEY NOT NULL,
                farm_id TEXT NOT NULL,
                role TEXT NOT NULL
                    CHECK(role IN ('customer','supplier')),
                name TEXT NOT NULL
                    CHECK(length(trim(name)) BETWEEN 1 AND 100),
                phone TEXT NOT NULL DEFAULT ''
                    CHECK(length(phone) <= 30),
                location TEXT NOT NULL DEFAULT ''
                    CHECK(length(location) <= 150),
                created_at INTEGER NOT NULL,
                FOREIGN KEY(farm_id)
                    REFERENCES farms(id)
                    ON DELETE RESTRICT
            )
        """.trimIndent())

        db.execSQL("""
            CREATE INDEX farm_contacts_lookup
            ON farm_contacts(farm_id,role,name)
        """.trimIndent())

        db.execSQL("""
            CREATE TABLE trade_contacts (
                event_id TEXT PRIMARY KEY NOT NULL,
                contact_id TEXT NOT NULL,
                FOREIGN KEY(event_id)
                    REFERENCES livestock_trades(event_id)
                    ON DELETE RESTRICT,
                FOREIGN KEY(contact_id)
                    REFERENCES farm_contacts(id)
                    ON DELETE RESTRICT
            )
        """.trimIndent())

        db.execSQL("""
            CREATE INDEX trade_contacts_lookup
            ON trade_contacts(contact_id)
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER validate_trade_contact
            BEFORE INSERT ON trade_contacts
            BEGIN
                SELECT CASE WHEN NOT EXISTS (
                    SELECT 1
                    FROM livestock_events e
                    JOIN livestock l
                        ON l.id = e.livestock_id
                    JOIN farm_contacts c
                        ON c.farm_id = l.farm_id
                    WHERE e.id = NEW.event_id
                    AND c.id = NEW.contact_id
                    AND (
                        (e.event_type = 'sale'
                            AND c.role = 'customer')
                        OR
                        (e.event_type = 'purchase'
                            AND c.role = 'supplier')
                    )
                )
                THEN RAISE(ABORT, 'Invalid trade contact')
                END;
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER prevent_trade_contact_replacement
            BEFORE INSERT ON trade_contacts
            WHEN EXISTS (
                SELECT 1 FROM trade_contacts
                WHERE event_id = NEW.event_id
            )
            BEGIN
                SELECT RAISE(ABORT, 'Trade already assigned');
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_trade_contact_update
            BEFORE UPDATE ON trade_contacts
            BEGIN
                SELECT RAISE(ABORT, 'Trade contact is immutable');
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_trade_contact_delete
            BEFORE DELETE ON trade_contacts
            BEGIN
                SELECT RAISE(ABORT, 'Trade contact cannot be deleted');
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER protect_contact_identity
            BEFORE UPDATE OF id,farm_id,role ON farm_contacts
            BEGIN
                SELECT RAISE(ABORT, 'Contact identity cannot change');
            END
        """.trimIndent())

        db.execSQL("""
            CREATE TRIGGER prevent_contact_replacement
            BEFORE INSERT ON farm_contacts
            WHEN EXISTS (
                SELECT 1 FROM farm_contacts
                WHERE id = NEW.id
            )
            BEGIN
                SELECT RAISE(ABORT, 'Contact already exists');
            END
        """.trimIndent())
    }

    fun createContact(
        role: String,
        name: String,
        phone: String = "",
        location: String = ""
    ): String {
        val cleanName = name.trim()
        val cleanPhone = phone.trim()
        val cleanLocation = location.trim()

        require(role == "customer" || role == "supplier") {
            "Select customer or supplier."
        }

        require(cleanName.length in 1..100) {
            "Enter a valid name."
        }

        require(cleanPhone.length <= 30) {
            "Telephone number is too long."
        }

        require(
            cleanPhone.isEmpty() ||
                (
                    cleanPhone.all {
                        it in '0'..'9' || it in "+- ()"
                    } &&
                    cleanPhone.count { it in '0'..'9' } in 7..15
                )
        ) {
            "Enter a valid telephone number."
        }

        require(cleanLocation.length <= 150) {
            "Location is too long."
        }

        val db = writableDatabase
        val id = UUID.randomUUID().toString()

        db.beginTransaction()

        try {
            val farmId = requireNotNull(farm(db)) {
                "Create a farm first."
            }.first

            db.insertOrThrow(
                "farm_contacts",
                null,
                ContentValues().apply {
                    put("id", id)
                    put("farm_id", farmId)
                    put("role", role)
                    put("name", cleanName)
                    put("phone", cleanPhone)
                    put("location", cleanLocation)
                    put("created_at", System.currentTimeMillis())
                }
            )

            db.setTransactionSuccessful()
            return id
        } finally {
            db.endTransaction()
        }
    }

    fun contacts(): List<FarmContact> {
        val db = readableDatabase
        val farmId = farm(db)?.first ?: return emptyList()

        return db.rawQuery(
            """
            SELECT id,role,name,phone,location
            FROM farm_contacts
            WHERE farm_id = ?
            ORDER BY name COLLATE NOCASE,id
            """.trimIndent(),
            arrayOf(farmId)
        ).use { cursor ->
            buildList {
                while (cursor.moveToNext()) {
                    add(
                        FarmContact(
                            id = cursor.getString(0),
                            role = cursor.getString(1),
                            name = cursor.getString(2),
                            phone = cursor.getString(3),
                            location = cursor.getString(4)
                        )
                    )
                }
            }
        }
    }

    private fun linkedContactId(
        db: SQLiteDatabase,
        eventId: String
    ): String? =
        db.rawQuery(
            "SELECT contact_id FROM trade_contacts WHERE event_id = ?",
            arrayOf(eventId)
        ).use {
            if (it.moveToFirst()) it.getString(0) else null
        }

    fun contactTradeLinks(): Map<String, String> {
        val db = readableDatabase
        val farmId = farm(db)?.first ?: return emptyMap()

        return db.rawQuery(
            """
            SELECT tc.event_id,tc.contact_id
            FROM trade_contacts tc
            JOIN farm_contacts c ON c.id = tc.contact_id
            JOIN livestock_events e ON e.id = tc.event_id
            JOIN livestock l ON l.id = e.livestock_id
            WHERE c.farm_id = ? AND l.farm_id = ?
            """.trimIndent(),
            arrayOf(farmId, farmId)
        ).use { cursor ->
            buildMap {
                while (cursor.moveToNext()) {
                    put(cursor.getString(0),cursor.getString(1))
                }
            }
        }
    }

    fun contactTransactions(
        contactId: String
    ): List<LivestockTrade> {
        val links = contactTradeLinks()

        return financialTransactions().filter {
            links[it.eventId] == contactId
        }
    }

    fun documentAccount(contactId: String): DocumentAccount {
        val db = readableDatabase

        db.beginTransactionNonExclusive()

        try {
            val selectedFarm = requireNotNull(farm(db))

            val contact = contacts().singleOrNull {
                it.id == contactId
            } ?: error("Contact is not in the active farm.")

            val trades = contactTransactions(contactId)

            val payments = trades.associate {
                it.eventId to tradePaymentHistory(it.eventId)
            }

            val account = DocumentAccount(
                farmId = selectedFarm.first,
                farmName = selectedFarm.second,
                contact = contact,
                entries = FinancialDocumentEngine.ledger(
                    contact, trades, payments
                )
            )

            db.setTransactionSuccessful()
            return account
        } finally {
            db.endTransaction()
        }
    }

    fun contactOutstanding(contactId: String): Long =
        contactTransactions(contactId).fold(0L) { total, trade ->
            Math.addExact(total, trade.outstandingUgx)
        }

    private fun createFarmSelection(db: SQLiteDatabase) {
        db.execSQL("""
            CREATE TABLE farm_selection (
                slot INTEGER PRIMARY KEY CHECK(slot = 1),
                farm_id TEXT NOT NULL
                    REFERENCES farms(id) ON DELETE RESTRICT
            )
        """.trimIndent())

        db.execSQL("""
            INSERT INTO farm_selection(slot,farm_id)
            SELECT 1,id FROM farms
            ORDER BY rowid LIMIT 1
        """.trimIndent())
    }

    private fun farm(db: SQLiteDatabase): Pair<String,String>? =
        db.rawQuery(
            """
            SELECT f.id,f.name
            FROM farms f
            JOIN farm_selection s ON s.farm_id = f.id
            WHERE s.slot = 1
            """.trimIndent(),
            null
        ).use {
            if (it.moveToFirst()) {
                it.getString(0) to it.getString(1)
            } else null
        }

    fun farmName(): String? =
        farm(readableDatabase)?.second

    fun activeFarmId(): String? =
        farm(readableDatabase)?.first

    fun availableFarms(): List<ManagedFarm> =
        readableDatabase.rawQuery(
            """
            SELECT f.id,f.name,
                   CASE WHEN f.id = s.farm_id THEN 1 ELSE 0 END,
                   COUNT(l.id),
                   COALESCE(SUM(l.remaining_quantity),0)
            FROM farms f
            LEFT JOIN farm_selection s ON s.slot = 1
            LEFT JOIN livestock l ON l.farm_id = f.id
            GROUP BY f.id,f.name,s.farm_id
            ORDER BY f.name COLLATE NOCASE,f.id
            """.trimIndent(),
            null
        ).use { cursor ->
            buildList {
                while (cursor.moveToNext()) {
                    add(
                        ManagedFarm(
                            cursor.getString(0),
                            cursor.getString(1),
                            cursor.getInt(2) == 1,
                            cursor.getLong(3),
                            cursor.getLong(4)
                        )
                    )
                }
            }
        }

    private fun validFarmName(
        db: SQLiteDatabase,
        name: String,
        excludedId: String? = null
    ): String {
        val clean = name.trim()

        require(clean.length in 1..100) {
            "Enter a valid farm name."
        }

        db.rawQuery(
            "SELECT id,name FROM farms",
            null
        ).use { cursor ->
            while (cursor.moveToNext()) {
                if (cursor.getString(0) != excludedId) {
                    require(
                        !cursor.getString(1).trim()
                            .equals(clean, ignoreCase = true)
                    ) {
                        "A farm with this name already exists."
                    }
                }
            }
        }

        return clean
    }

    private fun selectFarm(
        db: SQLiteDatabase,
        farmId: String
    ) {
        db.rawQuery(
            "SELECT id FROM farms WHERE id = ?",
            arrayOf(farmId)
        ).use {
            require(it.moveToFirst()) {
                "Farm does not exist."
            }
        }

        db.execSQL(
            """
            INSERT OR REPLACE INTO farm_selection(slot,farm_id)
            VALUES(1,?)
            """.trimIndent(),
            arrayOf<Any>(farmId)
        )
    }

    fun createFarm(name: String) {
        val db = writableDatabase
        db.beginTransaction()

        try {
            val clean = validFarmName(db, name)
            val id = UUID.randomUUID().toString()

            db.insertOrThrow(
                "farms",
                null,
                ContentValues().apply {
                    put("id", id)
                    put("name", clean)
                }
            )

            selectFarm(db, id)
            db.setTransactionSuccessful()
        } finally {
            db.endTransaction()
        }
    }

    fun switchFarm(farmId: String) {
        val db = writableDatabase
        db.beginTransaction()

        try {
            selectFarm(db, farmId)
            db.setTransactionSuccessful()
        } finally {
            db.endTransaction()
        }
    }

    fun renameFarm(
        farmId: String,
        name: String
    ) {
        val db = writableDatabase
        db.beginTransaction()

        try {
            val clean = validFarmName(db, name, farmId)

            val count = db.update(
                "farms",
                ContentValues().apply {
                    put("name", clean)
                },
                "id = ?",
                arrayOf(farmId)
            )

            require(count == 1) {
                "Farm does not exist."
            }

            db.setTransactionSuccessful()
        } finally {
            db.endTransaction()
        }
    }

    fun register(
        code: String,
        species: String,
        type: String,
        sex: String,
        quantity: Int
    ) {
        val clean = code.trim()

        require(clean.length in 1..50) {
            "Enter a valid livestock code."
        }

        require(species in SPECIES) {
            "Unsupported species."
        }

        require(type in listOf("individual","batch"))
        require(sex in listOf("male","female","unknown","mixed"))

        require(quantity in 1..1000000) {
            "Enter a positive population."
        }

        require(type == "batch" || quantity == 1)
        require(type == "batch" || sex != "mixed")

        val db = writableDatabase
        val id = UUID.randomUUID().toString()
        val timestamp = System.currentTimeMillis()

        db.beginTransaction()

        try {
            val farmId = requireNotNull(farm(db)) {
                "Create a farm first."
            }.first

            db.insertOrThrow(
                "livestock", null,
                ContentValues().apply {
                    put("id", id)
                    put("farm_id", farmId)
                    put("code", clean)
                    put("species", species)
                    put("registration_type", type)
                    put("sex", sex)
                    put("initial_quantity", quantity)
                    put("remaining_quantity", quantity)
                    put("created_at", timestamp)
                }
            )

            db.insertOrThrow(
                "livestock_events", null,
                ContentValues().apply {
                    put("id", UUID.randomUUID().toString())
                    put("livestock_id", id)
                    put("event_type", "registration")
                    put("quantity", quantity)
                    put("created_at", timestamp)
                    put("event_at", timestamp)
                    put("population_delta", quantity)
                    put("reason", "")
                    put("notes", "")
                }
            )

            db.setTransactionSuccessful()
        } finally {
            db.endTransaction()
        }
    }

    fun recordPopulationEvent(
        livestockId: String,
        eventType: String,
        quantity: Int,
        eventAt: Long = System.currentTimeMillis(),
        reason: String = "",
        notes: String = ""
    ): Int = recordMovementInternal(
        livestockId = livestockId,
        eventType = eventType,
        quantity = quantity,
        eventAt = eventAt,
        reason = reason,
        notes = notes,
        eventId = UUID.randomUUID().toString()
    )

    private fun recordMovementInternal(
        livestockId: String,
        eventType: String,
        quantity: Int,
        eventAt: Long,
        reason: String,
        notes: String,
        eventId: String
    ): Int {
        require(quantity in 1..1000000) {
            "Enter a valid positive quantity."
        }

        val cleanReason = reason.trim()
        val cleanNotes = notes.trim()
        val now = System.currentTimeMillis()

        require(eventAt in 1..now) {
            "Enter a valid event date."
        }

        require(cleanReason.length <= 250) {
            "Reason is too long."
        }

        require(cleanNotes.length <= 2000) {
            "Notes are too long."
        }

        val delta = when (eventType) {
            "birth", "purchase", "arrival",
            "correction_in" -> quantity

            "sale", "death", "slaughter",
            "departure", "correction_out" -> -quantity

            else -> throw IllegalArgumentException(
                "Unsupported population event."
            )
        }

        if (eventType.startsWith("correction_")) {
            require(cleanReason.isNotBlank()) {
                "A correction requires a reason."
            }
        }

        val db = writableDatabase
        db.beginTransaction()

        try {
            val farmId = requireNotNull(farm(db)) {
                "Create a farm first."
            }.first

            val current = db.rawQuery(
                """
                SELECT registration_type,
                       remaining_quantity,
                       created_at
                FROM livestock
                WHERE id = ? AND farm_id = ?
                """.trimIndent(),
                arrayOf(livestockId, farmId)
            ).use {
                require(it.moveToFirst()) {
                    "Livestock record not found."
                }

                Triple(
                    it.getString(0),
                    it.getInt(1),
                    it.getLong(2)
                )
            }

            require(eventAt >= current.third) {
                "Event cannot precede registration."
            }

            val lastEventAt = db.rawQuery(
                """
                SELECT MAX(event_at)
                FROM livestock_events
                WHERE livestock_id = ?
                """.trimIndent(),
                arrayOf(livestockId)
            ).use {
                check(it.moveToFirst())
                it.getLong(0)
            }

            require(eventAt >= lastEventAt) {
                "Event date precedes an existing event."
            }

            if (current.first == "individual") {
                require(
                    delta < 0 ||
                    eventType == "correction_in"
                ) {
                    "Register new individual animals separately."
                }
            }

            val next = current.second.toLong() +
                delta.toLong()

            require(next in 0L..1000000L) {
                "Invalid resulting livestock population."
            }

            require(
                current.first == "batch" || next <= 1L
            ) {
                "Individual livestock cannot exceed one animal."
            }

            val updated = db.update(
                "livestock",
                ContentValues().apply {
                    put("remaining_quantity", next.toInt())
                },
                "id = ? AND farm_id = ? AND remaining_quantity = ?",
                arrayOf(
                    livestockId,
                    farmId,
                    current.second.toString()
                )
            )

            check(updated == 1) {
                "Livestock population update failed."
            }

            db.insertOrThrow(
                "livestock_events",
                null,
                ContentValues().apply {
                    put("id", eventId)
                    put("livestock_id", livestockId)
                    put("event_type", eventType)
                    put("quantity", quantity)
                    put("created_at", now)
                    put("event_at", eventAt)
                    put("population_delta", delta)
                    put("reason", cleanReason)
                    put("notes", cleanNotes)
                }
            )

            db.setTransactionSuccessful()
            return next.toInt()

        } finally {
            db.endTransaction()
        }
    }

    fun recordTrade(
        requestId: String,
        livestockId: String,
        type: String,
        quantity: Int,
        unitPriceUgx: Long,
        paidUgx: Long,
        contactId: String? = null
    ): LivestockTrade {
        val key = requestId.trim()

        require(key.length in 1..100) {
            "A valid transaction identifier is required."
        }

        require(type == "sale" || type == "purchase") {
            "Select sale or purchase."
        }

        require(livestockId.isNotBlank()) {
            "Select livestock."
        }

        LivestockMoney.validatePayment(
            quantity,
            unitPriceUgx,
            paidUgx
        )

        val db = writableDatabase

        db.beginTransaction()

        try {
            val farmId = requireNotNull(farm(db)) {
                "Create a farm first."
            }.first

            val existing = readTrades(
                db,
                farmId,
                key
            ).singleOrNull()

            if (existing != null) {
                require(
                    existing.livestockId == livestockId &&
                    existing.type == type &&
                    existing.quantity == quantity &&
                    existing.unitPriceUgx == unitPriceUgx &&
                    existing.initialPaidUgx == paidUgx &&
                    linkedContactId(db, existing.eventId) == contactId
                ) {
                    "Transaction identifier was already used differently."
                }

                db.setTransactionSuccessful()
                return existing
            }

            val eventId = UUID.randomUUID().toString()

            recordMovementInternal(
                livestockId = livestockId,
                eventType = type,
                quantity = quantity,
                eventAt = System.currentTimeMillis(),
                reason = "",
                notes = "",
                eventId = eventId
            )

            db.insertOrThrow(
                "livestock_trades",
                null,
                ContentValues().apply {
                    put("request_id", key)
                    put("event_id", eventId)
                    put("unit_ugx", unitPriceUgx)
                    put("paid_ugx", paidUgx)
                }
            )

            if (contactId != null) {
                val requiredRole = if (type == "sale") {
                    "customer"
                } else {
                    "supplier"
                }

                db.rawQuery(
                    """
                    SELECT id FROM farm_contacts
                    WHERE id = ? AND farm_id = ? AND role = ?
                    """.trimIndent(),
                    arrayOf(contactId, farmId, requiredRole)
                ).use {
                    require(it.moveToFirst()) {
                        "Contact does not belong to this farm or transaction type."
                    }
                }

                db.insertOrThrow(
                    "trade_contacts",
                    null,
                    ContentValues().apply {
                        put("event_id", eventId)
                        put("contact_id", contactId)
                    }
                )
            }

            val result = readTrades(
                db,
                farmId,
                key
            ).single()

            check(result.eventId == eventId)

            db.setTransactionSuccessful()

            return result
        } finally {
            db.endTransaction()
        }
    }

    private fun readTrades(
        db: SQLiteDatabase,
        farmId: String,
        requestId: String?
    ): List<LivestockTrade> {
        val selection = if (requestId == null) {
            "WHERE l.farm_id = ?"
        } else {
            "WHERE l.farm_id = ? AND t.request_id = ?"
        }

        val arguments = if (requestId == null) {
            arrayOf(farmId)
        } else {
            arrayOf(farmId, requestId)
        }

        return db.rawQuery(
            """
            SELECT
                t.request_id,
                t.event_id,
                l.id,
                l.code,
                l.species,
                e.event_type,
                e.quantity,
                t.unit_ugx,
                t.paid_ugx + COALESCE((
                    SELECT SUM(p.amount_ugx)
                    FROM trade_payments p
                    WHERE p.event_id = t.event_id
                ), 0),
                e.event_at,
                t.paid_ugx
            FROM livestock_trades t
            JOIN livestock_events e
                ON e.id = t.event_id
            JOIN livestock l
                ON l.id = e.livestock_id
            $selection
            ORDER BY e.event_at DESC,
                     e.created_at DESC,
                     t.request_id DESC
            """.trimIndent(),
            arguments
        ).use { cursor ->
            buildList {
                while (cursor.moveToNext()) {
                    add(
                        LivestockTrade(
                            requestId = cursor.getString(0),
                            eventId = cursor.getString(1),
                            livestockId = cursor.getString(2),
                            livestockCode = cursor.getString(3),
                            species = cursor.getString(4),
                            type = cursor.getString(5),
                            quantity = cursor.getInt(6),
                            unitPriceUgx = cursor.getLong(7),
                            paidUgx = cursor.getLong(8),
                            eventAt = cursor.getLong(9),
                            initialPaidUgx = cursor.getLong(10)
                        )
                    )
                }
            }
        }
    }

    private fun findTradePayment(
        db: SQLiteDatabase,
        requestId: String
    ): LivestockTradePayment? {
        return db.rawQuery(
            """
            SELECT request_id, event_id, amount_ugx,
                   payment_at, created_at, reference, notes
            FROM trade_payments
            WHERE request_id = ?
            """.trimIndent(),
            arrayOf(requestId)
        ).use { cursor ->
            if (!cursor.moveToFirst()) {
                null
            } else {
                LivestockTradePayment(
                    requestId = cursor.getString(0),
                    eventId = cursor.getString(1),
                    amountUgx = cursor.getLong(2),
                    paymentAt = cursor.getLong(3),
                    createdAt = cursor.getLong(4),
                    reference = cursor.getString(5),
                    notes = cursor.getString(6)
                )
            }
        }
    }

    private fun requireFarmTrade(
        db: SQLiteDatabase,
        farmId: String,
        eventId: String
    ): LivestockTrade {
        val requestId = db.rawQuery(
            """
            SELECT t.request_id
            FROM livestock_trades t
            JOIN livestock_events e
                ON e.id = t.event_id
            JOIN livestock l
                ON l.id = e.livestock_id
            WHERE t.event_id = ?
              AND l.farm_id = ?
            """.trimIndent(),
            arrayOf(eventId, farmId)
        ).use { cursor ->
            require(cursor.moveToFirst()) {
                "Trade does not belong to the active farm."
            }

            cursor.getString(0)
        }

        return readTrades(
            db,
            farmId,
            requestId
        ).single()
    }

    fun recordTradePayment(
        requestId: String,
        eventId: String,
        amountUgx: Long,
        paymentAt: Long,
        reference: String = "",
        notes: String = ""
    ): LivestockTradePayment {
        val key = requestId.trim()
        val cleanReference = reference.trim()
        val cleanNotes = notes.trim()
        val now = System.currentTimeMillis()

        require(key.length in 1..100) {
            "A valid payment identifier is required."
        }

        require(eventId.isNotBlank()) {
            "Select an existing financial transaction."
        }

        require(amountUgx > 0L) {
            "Payment must be greater than zero."
        }

        require(paymentAt in 1L..now) {
            "Enter a valid payment date."
        }

        require(cleanReference.length <= 100) {
            "Payment reference is too long."
        }

        require(cleanNotes.length <= 2000) {
            "Payment notes are too long."
        }

        val db = writableDatabase
        db.beginTransaction()

        try {
            val farmId = requireNotNull(farm(db)) {
                "Create a farm first."
            }.first

            val trade = requireFarmTrade(
                db,
                farmId,
                eventId
            )

            require(paymentAt >= trade.eventAt) {
                "Payment cannot precede the original trade."
            }

            val existing = findTradePayment(db, key)

            if (existing != null) {
                require(
                    existing.eventId == eventId &&
                    existing.amountUgx == amountUgx &&
                    existing.paymentAt == paymentAt &&
                    existing.reference == cleanReference &&
                    existing.notes == cleanNotes
                ) {
                    "Payment identifier was already used differently."
                }

                db.setTransactionSuccessful()
                return existing
            }

            require(amountUgx <= trade.outstandingUgx) {
                "Payment exceeds the outstanding balance."
            }

            db.insertOrThrow(
                "trade_payments",
                null,
                ContentValues().apply {
                    put("request_id", key)
                    put("event_id", eventId)
                    put("amount_ugx", amountUgx)
                    put("payment_at", paymentAt)
                    put("created_at", now)
                    put("reference", cleanReference)
                    put("notes", cleanNotes)
                }
            )

            val result = requireNotNull(
                findTradePayment(db, key)
            )

            val updated = requireFarmTrade(
                db,
                farmId,
                eventId
            )

            check(
                updated.outstandingUgx ==
                    Math.subtractExact(
                        trade.outstandingUgx,
                        amountUgx
                    )
            ) {
                "Payment reconciliation failed."
            }

            check(
                updated.initialPaidUgx ==
                    trade.initialPaidUgx
            ) {
                "Original payment changed unexpectedly."
            }

            db.setTransactionSuccessful()
            return result
        } finally {
            db.endTransaction()
        }
    }

    fun tradePaymentHistory(
        eventId: String
    ): List<LivestockTradePayment> {
        val db = readableDatabase
        val farmId = farm(db)?.first ?: return emptyList()

        return db.rawQuery(
            """
            SELECT p.request_id, p.event_id, p.amount_ugx,
                   p.payment_at, p.created_at,
                   p.reference, p.notes
            FROM trade_payments p
            JOIN livestock_trades t
                ON t.event_id = p.event_id
            JOIN livestock_events e
                ON e.id = t.event_id
            JOIN livestock l
                ON l.id = e.livestock_id
            WHERE p.event_id = ?
              AND l.farm_id = ?
            ORDER BY p.payment_at DESC,
                     p.created_at DESC,
                     p.request_id DESC
            """.trimIndent(),
            arrayOf(eventId, farmId)
        ).use { cursor ->
            buildList {
                while (cursor.moveToNext()) {
                    add(
                        LivestockTradePayment(
                            requestId = cursor.getString(0),
                            eventId = cursor.getString(1),
                            amountUgx = cursor.getLong(2),
                            paymentAt = cursor.getLong(3),
                            createdAt = cursor.getLong(4),
                            reference = cursor.getString(5),
                            notes = cursor.getString(6)
                        )
                    )
                }
            }
        }
    }

    fun financialTransactions(): List<LivestockTrade> {
        val db = readableDatabase

        val farmId = farm(db)?.first ?: return emptyList()

        return readTrades(db, farmId, null)
    }

    fun financialSummary(): LivestockFinanceSummary =
        LivestockMoney.summarize(financialTransactions())

    fun populationHistory(
        livestockId: String
    ): List<LocalLivestockEvent> {
        val db = readableDatabase
        val farmId = farm(db)?.first ?: return emptyList()

        return db.rawQuery(
            """
            SELECT e.id, e.livestock_id, e.event_type,
                   e.quantity, e.population_delta,
                   e.event_at, e.created_at,
                   e.reason, e.notes
            FROM livestock_events e
            JOIN livestock l ON l.id = e.livestock_id
            WHERE e.livestock_id = ? AND l.farm_id = ?
            ORDER BY e.event_at DESC,
                     e.created_at DESC,
                     e.rowid DESC
            """.trimIndent(),
            arrayOf(livestockId, farmId)
        ).use { cursor ->
            buildList {
                while (cursor.moveToNext()) {
                    add(
                        LocalLivestockEvent(
                            cursor.getString(0),
                            cursor.getString(1),
                            cursor.getString(2),
                            cursor.getInt(3),
                            cursor.getInt(4),
                            cursor.getLong(5),
                            cursor.getLong(6),
                            cursor.getString(7),
                            cursor.getString(8)
                        )
                    )
                }
            }
        }
    }

    fun animals(): List<LocalLivestock> {
        val db = readableDatabase
        val farmId = farm(db)?.first ?: return emptyList()

        return db.rawQuery(
            """
            SELECT id,code,species,registration_type,sex,
                   initial_quantity,remaining_quantity
            FROM livestock
            WHERE farm_id = ?
            ORDER BY code
            """.trimIndent(),
            arrayOf(farmId)
        ).use { cursor ->
            buildList {
                while (cursor.moveToNext()) {
                    add(
                        LocalLivestock(
                            cursor.getString(0),
                            cursor.getString(1),
                            cursor.getString(2),
                            cursor.getString(3),
                            cursor.getString(4),
                            cursor.getInt(5),
                            cursor.getInt(6)
                        )
                    )
                }
            }
        }
    }

    fun summary(): FarmSummary {
        val db = readableDatabase
        val workspace = farm(db) ?: return FarmSummary(null,0)

        val total = db.rawQuery(
            """
            SELECT COALESCE(SUM(remaining_quantity),0)
            FROM livestock WHERE farm_id = ?
            """.trimIndent(),
            arrayOf(workspace.first)
        ).use {
            it.moveToFirst()
            it.getLong(0)
        }

        return FarmSummary(workspace.second,total)
    }

    companion object {
        val SPECIES = listOf("pig","cattle","goat","chicken","sheep","duck","turkey","rabbit","goose","guinea_fowl","quail","other")
    }
}
