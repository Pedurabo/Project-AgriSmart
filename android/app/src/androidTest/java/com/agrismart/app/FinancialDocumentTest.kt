package com.agrismart.app

import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class FinancialDocumentTest {

    private fun account(
        role: String = "customer"
    ): DocumentAccount {
        val contact = FarmContact(
            "qa-contact", role, "QA Contact", "", ""
        )

        val trade = LivestockTrade(
            requestId = "trade-request",
            eventId = "event-one",
            livestockId = "animal-one",
            livestockCode = "QA-01",
            species = "Cattle",
            type = if (role == "customer") "sale" else "purchase",
            quantity = 2,
            unitPriceUgx = 50000L,
            paidUgx = 50000L,
            eventAt = 1000L,
            initialPaidUgx = 20000L
        )

        val payment = LivestockTradePayment(
            requestId = "payment-one",
            eventId = trade.eventId,
            amountUgx = 30000L,
            paymentAt = 3000L,
            createdAt = 4000L,
            reference = "QA-REF",
            notes = "Isolated test"
        )

        return DocumentAccount(
            "qa-farm",
            "QA Farm",
            contact,
            FinancialDocumentEngine.ledger(
                contact,
                listOf(trade),
                mapOf(trade.eventId to listOf(payment))
            )
        )
    }

    @Test
    fun customerStatementIncludesOpeningBalance() {
        val statement = FinancialDocumentEngine.statement(
            account(),
            DocumentPeriod(2000L, 4000L)
        )

        assertEquals(80000L, statement.opening)
        assertEquals(0L, statement.charges)
        assertEquals(30000L, statement.payments)
        assertEquals(50000L, statement.closing)
    }

    @Test
    fun supplierStatementIncludesInitialPayment() {
        val statement = FinancialDocumentEngine.statement(
            account("supplier"),
            DocumentPeriod(0L, 3000L)
        )

        assertEquals(100000L, statement.charges)
        assertEquals(20000L, statement.payments)
        assertEquals(80000L, statement.closing)
    }

    @Test
    fun periodEndIsExclusive() {
        val statement = FinancialDocumentEngine.statement(
            account(),
            DocumentPeriod(1000L, 3000L)
        )

        assertEquals(2, statement.lines.size)
        assertEquals(80000L, statement.closing)
    }

    @Test
    fun emptyPeriodPreservesOpeningBalance() {
        val statement = FinancialDocumentEngine.statement(
            account(),
            DocumentPeriod(5000L, 6000L)
        )

        assertTrue(statement.lines.isEmpty())
        assertEquals(50000L, statement.opening)
        assertEquals(statement.opening, statement.closing)
    }

    @Test
    fun receiptUsesHistoricalTradeBalance() {
        val account = account()

        assertEquals(
            80000L,
            FinancialDocumentEngine.tradeBalanceAfter(
                account, "INITIAL-event-one"
            )
        )

        assertEquals(
            50000L,
            FinancialDocumentEngine.tradeBalanceAfter(
                account, "PAY-payment-one"
            )
        )
    }

    @Test
    fun nativePdfCanBeOpened() {
        val context = InstrumentationRegistry
            .getInstrumentation().targetContext

        check(context.packageName == "com.agrismart.app.qa")

        val file = FinancialDocumentPdf.statement(
            context,
            FinancialDocumentEngine.statement(
                account(),
                DocumentPeriod(0L, 5000L)
            )
        )

        try {
            assertTrue(file.length() > 0L)

            val descriptor = ParcelFileDescriptor.open(
                file,
                ParcelFileDescriptor.MODE_READ_ONLY
            )

            PdfRenderer(descriptor).use { renderer ->
                assertTrue(renderer.pageCount >= 1)
            }
        } finally {
            file.delete()
        }
    }

    @Test
    fun nativeReceiptCanBeOpened() {
        val context = InstrumentationRegistry
            .getInstrumentation().targetContext

        check(context.packageName == "com.agrismart.app.qa")

        val file = FinancialDocumentPdf.receipt(
            context, account(), "PAY-payment-one"
        )

        try {
            val descriptor = ParcelFileDescriptor.open(
                file,
                ParcelFileDescriptor.MODE_READ_ONLY
            )

            PdfRenderer(descriptor).use {
                assertTrue(it.pageCount >= 1)
            }
        } finally {
            file.delete()
        }
    }

    @Test
    fun longStatementCreatesMultiplePages() {
        val context = InstrumentationRegistry
            .getInstrumentation().targetContext

        check(context.packageName == "com.agrismart.app.qa")

        val original = account()

        val entries = (1..100).map {
            DocumentLedgerEntry(
                id = "charge-$it",
                eventId = "event-$it",
                at = it.toLong(),
                order = 0,
                createdAt = it.toLong(),
                description = "QA livestock transaction $it",
                charge = 1000L,
                payment = 0L
            )
        }

        val statement = FinancialDocumentEngine.statement(
            original.copy(entries = entries),
            DocumentPeriod(0L, 1000L)
        )

        assertEquals(100000L, statement.closing)

        val file = FinancialDocumentPdf.statement(
            context, statement
        )

        try {
            val descriptor = ParcelFileDescriptor.open(
                file,
                ParcelFileDescriptor.MODE_READ_ONLY
            )

            PdfRenderer(descriptor).use {
                assertTrue(it.pageCount > 1)
            }
        } finally {
            file.delete()
        }
    }
}
