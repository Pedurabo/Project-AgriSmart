package com.agrismart.app

import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

internal data class DocumentPeriod(
    val start: Long,
    val endExclusive: Long
) {
    init {
        require(start >= 0L)
        require(endExclusive > start)
    }

    companion object {
        fun dates(
            from: String,
            to: String,
            zone: ZoneId = ZoneId.systemDefault()
        ): DocumentPeriod {
            val first = LocalDate.parse(from)
            val last = LocalDate.parse(to)
            require(!last.isBefore(first))
            require(!last.isAfter(LocalDate.now(zone)))

            return DocumentPeriod(
                first.atStartOfDay(zone).toInstant().toEpochMilli(),
                last.plusDays(1).atStartOfDay(zone)
                    .toInstant().toEpochMilli()
            )
        }
    }
}

internal data class DocumentLedgerEntry(
    val id: String,
    val eventId: String,
    val at: Long,
    val order: Int,
    val createdAt: Long,
    val description: String,
    val charge: Long,
    val payment: Long,
    val reference: String = "",
    val notes: String = ""
) {
    init {
        require(charge >= 0L && payment >= 0L)
        require((charge > 0L) != (payment > 0L))
    }
}

internal data class DocumentAccount(
    val farmId: String,
    val farmName: String,
    val contact: FarmContact,
    val entries: List<DocumentLedgerEntry>
)

internal data class StatementLine(
    val entry: DocumentLedgerEntry,
    val balance: Long
)

internal data class FinancialStatement(
    val account: DocumentAccount,
    val period: DocumentPeriod,
    val opening: Long,
    val charges: Long,
    val payments: Long,
    val closing: Long,
    val lines: List<StatementLine>
)

internal object FinancialDocumentEngine {

    fun ordered(
        entries: List<DocumentLedgerEntry>
    ): List<DocumentLedgerEntry> =
        entries.sortedWith(
            compareBy<DocumentLedgerEntry> { it.at }
                .thenBy { it.order }
                .thenBy { it.createdAt }
                .thenBy { it.id }
        )

    fun ledger(
        contact: FarmContact,
        trades: List<LivestockTrade>,
        payments: Map<String, List<LivestockTradePayment>>
    ): List<DocumentLedgerEntry> {
        require(contact.role in setOf("customer", "supplier"))

        val expectedType =
            if (contact.role == "customer") "sale" else "purchase"

        require(trades.map { it.eventId }.distinct().size == trades.size)

        val entries = mutableListOf<DocumentLedgerEntry>()

        trades.forEach { trade ->
            require(trade.type == expectedType)
            require(trade.totalUgx > 0L)
            require(trade.initialPaidUgx in 0L..trade.totalUgx)

            val description =
                "${trade.species} / ${trade.livestockCode} / Qty ${trade.quantity}"

            entries.add(
                DocumentLedgerEntry(
                    id = "TRADE-${trade.eventId}",
                    eventId = trade.eventId,
                    at = trade.eventAt,
                    order = 0,
                    createdAt = trade.eventAt,
                    description = description,
                    charge = trade.totalUgx,
                    payment = 0L,
                    reference = trade.requestId
                )
            )

            if (trade.initialPaidUgx > 0L) {
                entries.add(
                    DocumentLedgerEntry(
                        id = "INITIAL-${trade.eventId}",
                        eventId = trade.eventId,
                        at = trade.eventAt,
                        order = 1,
                        createdAt = trade.eventAt,
                        description = "Initial payment",
                        charge = 0L,
                        payment = trade.initialPaidUgx,
                        reference = trade.requestId
                    )
                )
            }

            var totalPaid = trade.initialPaidUgx

            payments[trade.eventId].orEmpty().forEach { payment ->
                require(payment.eventId == trade.eventId)
                require(payment.paymentAt >= trade.eventAt)
                require(payment.amountUgx > 0L)

                totalPaid = Math.addExact(
                    totalPaid, payment.amountUgx
                )

                entries.add(
                    DocumentLedgerEntry(
                        id = "PAY-${payment.requestId}",
                        eventId = trade.eventId,
                        at = payment.paymentAt,
                        order = 2,
                        createdAt = payment.createdAt,
                        description = "Subsequent payment",
                        charge = 0L,
                        payment = payment.amountUgx,
                        reference = payment.reference,
                        notes = payment.notes
                    )
                )
            }

            require(totalPaid == trade.paidUgx)
            require(totalPaid <= trade.totalUgx)
        }

        require(entries.map { it.id }.distinct().size == entries.size)

        return ordered(entries)
    }

    fun statement(
        account: DocumentAccount,
        period: DocumentPeriod
    ): FinancialStatement {
        var opening = 0L
        var charges = 0L
        var payments = 0L

        val entries = ordered(account.entries)

        entries.filter { it.at < period.start }.forEach {
            opening = Math.subtractExact(
                Math.addExact(opening, it.charge),
                it.payment
            )
        }

        var balance = opening

        val lines = entries.filter {
            it.at >= period.start && it.at < period.endExclusive
        }.map {
            charges = Math.addExact(charges, it.charge)
            payments = Math.addExact(payments, it.payment)

            balance = Math.subtractExact(
                Math.addExact(balance, it.charge),
                it.payment
            )

            StatementLine(it, balance)
        }

        require(balance >= 0L)

        return FinancialStatement(
            account, period, opening, charges,
            payments, balance, lines
        )
    }

    fun tradeBalanceAfter(
        account: DocumentAccount,
        paymentId: String
    ): Long {
        val payment = account.entries.single {
            it.id == paymentId && it.payment > 0L
        }

        var balance = 0L

        for (entry in ordered(account.entries)) {
            if (entry.eventId != payment.eventId) continue

            balance = Math.subtractExact(
                Math.addExact(balance, entry.charge),
                entry.payment
            )

            if (entry.id == paymentId) return balance
        }

        error("Payment not found")
    }

    fun date(
        millis: Long,
        zone: ZoneId = ZoneId.systemDefault()
    ): String =
        Instant.ofEpochMilli(millis)
            .atZone(zone).toLocalDate().toString()
}
