package com.agrismart.app

import android.content.Context
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.pdf.PdfDocument
import java.io.File
import java.io.FileOutputStream
import java.text.NumberFormat
import java.util.Locale
import java.util.UUID

internal object FinancialDocumentPdf {

    private const val WIDTH = 595
    private const val HEIGHT = 842
    private const val LEFT = 40f
    private const val RIGHT = 555f
    private const val BOTTOM = 780f

    private fun money(value: Long): String =
        "UGX " + NumberFormat.getIntegerInstance(
            Locale.US
        ).format(value)

    private class Writer(
        private val pdf: PdfDocument,
        private val heading: String
    ) {
        private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
        private var page: PdfDocument.Page? = null
        private var number = 0
        private var y = 0f

        init {
            nextPage()
        }

        private fun text(
            value: String,
            x: Float,
            baseline: Float,
            size: Float,
            bold: Boolean,
            color: Int
        ) {
            paint.color = color
            paint.textSize = size
            paint.typeface = if (bold) {
                Typeface.DEFAULT_BOLD
            } else {
                Typeface.DEFAULT
            }

            requireNotNull(page).canvas.drawText(
                value, x, baseline, paint
            )
        }

        private fun finishPage() {
            val current = page ?: return

            text(
                "AgriSmart | Page $number",
                LEFT, 815f, 9f, false, Color.DKGRAY
            )

            pdf.finishPage(current)
            page = null
        }

        private fun nextPage() {
            finishPage()

            number++

            page = pdf.startPage(
                PdfDocument.PageInfo.Builder(
                    WIDTH, HEIGHT, number
                ).create()
            )

            text(
                "AGRISMART",
                LEFT, 42f, 13f, true,
                Color.rgb(25, 100, 65)
            )

            text(
                heading,
                LEFT, 67f, 18f, true, Color.BLACK
            )

            y = 92f
        }

        fun line(value: String, bold: Boolean = false) {
            val size = if (bold) 11f else 10f

            paint.textSize = size
            paint.typeface = if (bold) {
                Typeface.DEFAULT_BOLD
            } else {
                Typeface.DEFAULT
            }

            value.split('\n').forEach { paragraph ->
                var remaining = paragraph.replace('\r', ' ')

                if (remaining.isEmpty()) {
                    if (y > BOTTOM) nextPage()
                    y += 14f
                }

                while (remaining.isNotEmpty()) {
                    paint.textSize = size
                    paint.typeface = if (bold) {
                        Typeface.DEFAULT_BOLD
                    } else {
                        Typeface.DEFAULT
                    }

                    var count = paint.breakText(
                        remaining, true, RIGHT - LEFT, null
                    ).coerceAtLeast(1)

                    if (count < remaining.length) {
                        val space = remaining.lastIndexOf(
                            ' ', count - 1
                        )
                        if (space > 0) count = space
                    }

                    if (y > BOTTOM) nextPage()

                    text(
                        remaining.substring(0, count),
                        LEFT, y, size, bold, Color.BLACK
                    )

                    remaining = remaining.substring(count)
                        .trimStart()

                    y += 15f
                }
            }
        }

        fun space() {
            y += 8f
        }

        fun close() {
            finishPage()
        }
    }

    private fun generate(
        context: Context,
        prefix: String,
        title: String,
        content: (Writer) -> Unit
    ): File {
        val directory = File(
            context.cacheDir, "financial_documents"
        )

        check(directory.isDirectory || directory.mkdirs())

        val file = File(
            directory,
            "$prefix-${UUID.randomUUID()}.pdf"
        )

        val pdf = PdfDocument()

        try {
            val writer = Writer(pdf, title)

            try {
                content(writer)
            } finally {
                writer.close()
            }

            FileOutputStream(file).use {
                pdf.writeTo(it)
            }

            check(file.length() > 0L)
            return file
        } catch (e: Exception) {
            file.delete()
            throw e
        } finally {
            pdf.close()
        }
    }

    private fun identity(
        writer: Writer,
        account: DocumentAccount
    ) {
        writer.line("Farm: ${account.farmName}", true)

        writer.line(
            "${account.contact.role.replaceFirstChar { it.uppercase() }}: " +
                account.contact.name
        )

        if (account.contact.phone.isNotBlank()) {
            writer.line("Telephone: ${account.contact.phone}")
        }

        if (account.contact.location.isNotBlank()) {
            writer.line("Location: ${account.contact.location}")
        }

        writer.line(
            "Generated: " +
                FinancialDocumentEngine.date(System.currentTimeMillis())
        )

        writer.space()
    }

    fun statement(
        context: Context,
        statement: FinancialStatement
    ): File {
        val account = statement.account

        val customer = account.contact.role == "customer"

        return generate(
            context,
            "statement",
            if (customer) {
                "Customer account statement"
            } else {
                "Supplier account statement"
            }
        ) { writer ->
            identity(writer, account)

            writer.line(
                "Period: " +
                    FinancialDocumentEngine.date(statement.period.start) +
                    " to " +
                    FinancialDocumentEngine.date(
                        statement.period.endExclusive - 1L
                    )
            )

            writer.line(
                "Opening balance: ${money(statement.opening)}", true
            )

            writer.line(
                "Period charges: ${money(statement.charges)}"
            )

            writer.line(
                "Period payments: ${money(statement.payments)}"
            )

            writer.line(
                "Closing balance: ${money(statement.closing)}", true
            )

            writer.space()
            writer.line("Transaction history", true)

            if (statement.lines.isEmpty()) {
                writer.line("No transactions in this period.")
            }

            statement.lines.forEach { row ->
                val entry = row.entry

                writer.space()

                writer.line(
                    FinancialDocumentEngine.date(entry.at) +
                        " | " + entry.description,
                    true
                )

                writer.line("Record: ${entry.id}")

                if (entry.reference.isNotBlank()) {
                    writer.line("Reference: ${entry.reference}")
                }

                if (entry.charge > 0L) {
                    writer.line("Charge: ${money(entry.charge)}")
                }

                if (entry.payment > 0L) {
                    writer.line("Payment: ${money(entry.payment)}")
                }

                writer.line("Balance: ${money(row.balance)}")

                if (entry.notes.isNotBlank()) {
                    writer.line("Notes: ${entry.notes}")
                }
            }

            writer.space()

            writer.line(
                if (customer) {
                    "Amount owed to farm: ${money(statement.closing)}"
                } else {
                    "Amount owed by farm: ${money(statement.closing)}"
                },
                true
            )

            writer.line(
                "Generated from recorded livestock transactions. " +
                    "This is an account statement, not a tax invoice."
            )
        }
    }

    fun receipt(
        context: Context,
        account: DocumentAccount,
        paymentId: String
    ): File {
        val entry = account.entries.single {
            it.id == paymentId && it.payment > 0L
        }

        val customer = account.contact.role == "customer"

        val balance = FinancialDocumentEngine.tradeBalanceAfter(
            account, paymentId
        )

        val trade = account.entries.single {
            it.eventId == entry.eventId && it.charge > 0L
        }

        return generate(
            context,
            "receipt",
            if (customer) {
                "Customer payment receipt"
            } else {
                "Supplier payment record"
            }
        ) { writer ->
            identity(writer, account)

            writer.line("Receipt ID: ${entry.id}", true)

            writer.line(
                "Payment date: " +
                    FinancialDocumentEngine.date(entry.at)
            )

            writer.line(
                if (customer) {
                    "Received from: ${account.contact.name}"
                } else {
                    "Paid to: ${account.contact.name}"
                }
            )

            writer.line("Transaction: ${trade.description}")
            writer.line("Transaction ID: ${entry.eventId}")
            writer.line("Payment type: ${entry.description}")

            writer.space()

            writer.line(
                "Payment amount: ${money(entry.payment)}", true
            )

            writer.line(
                "Trade balance after payment: ${money(balance)}"
            )

            if (entry.reference.isNotBlank()) {
                writer.line("Reference: ${entry.reference}")
            }

            if (entry.notes.isNotBlank()) {
                writer.line("Notes: ${entry.notes}")
            }

            writer.space()

            writer.line(
                "This document reproduces an existing payment record. " +
                    "It does not create another payment."
            )

            writer.line(
                "Not an independent confirmation of bank or mobile money settlement."
            )
        }
    }
}
