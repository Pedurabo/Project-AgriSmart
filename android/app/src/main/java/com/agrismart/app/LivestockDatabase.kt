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
        3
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
        if (oldVersion !in 1..2 || newVersion != 3) {
            error("Unsupported local database migration")
        }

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

    private fun farm(db: SQLiteDatabase): Pair<String,String>? =
        db.rawQuery(
            "SELECT id,name FROM farms LIMIT 1",
            null
        ).use { cursor ->
            if (cursor.moveToFirst()) {
                cursor.getString(0) to cursor.getString(1)
            } else null
        }

    fun farmName(): String? =
        farm(readableDatabase)?.second

    fun createFarm(name: String) {
        val clean = name.trim()

        require(clean.length in 1..100) {
            "Enter a valid farm name."
        }

        val db = writableDatabase
        db.beginTransaction()

        try {
            require(farm(db) == null) {
                "A local farm already exists."
            }

            db.insertOrThrow(
                "farms", null,
                ContentValues().apply {
                    put("id", UUID.randomUUID().toString())
                    put("name", clean)
                }
            )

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
                    put("id", UUID.randomUUID().toString())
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
