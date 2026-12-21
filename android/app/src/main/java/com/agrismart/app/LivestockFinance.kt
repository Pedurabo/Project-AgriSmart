package com.agrismart.app

internal enum class LivestockPaymentStatus {
    UNPAID,
    PARTIALLY_PAID,
    PAID
}

internal data class LivestockTrade(
    val requestId: String,
    val eventId: String,
    val livestockId: String,
    val livestockCode: String,
    val species: String,
    val type: String,
    val quantity: Int,
    val unitPriceUgx: Long,
    val paidUgx: Long,
    val eventAt: Long,
    val initialPaidUgx: Long = paidUgx
) {
    val subsequentPaidUgx: Long
        get() = Math.subtractExact(
            paidUgx,
            initialPaidUgx
        )

    val totalUgx: Long
        get() = Math.multiplyExact(
            quantity.toLong(),
            unitPriceUgx
        )

    val outstandingUgx: Long
        get() = Math.subtractExact(
            totalUgx,
            paidUgx
        )

    val paymentStatus: LivestockPaymentStatus
        get() = when {
            paidUgx == 0L ->
                LivestockPaymentStatus.UNPAID

            paidUgx == totalUgx ->
                LivestockPaymentStatus.PAID

            else ->
                LivestockPaymentStatus.PARTIALLY_PAID
        }
}

internal data class LivestockFinanceSummary(
    val salesUgx: Long,
    val purchasesUgx: Long,
    val receivedUgx: Long,
    val paidUgx: Long,
    val receivableUgx: Long,
    val payableUgx: Long
) {
    val netCashFlowUgx: Long
        get() = Math.subtractExact(
            receivedUgx,
            paidUgx
        )
}

internal object LivestockMoney {

    fun total(
        quantity: Int,
        unitPriceUgx: Long
    ): Long {
        require(quantity in 1..1000000) {
            "Enter a valid livestock quantity."
        }

        require(unitPriceUgx > 0L) {
            "Unit price must be greater than zero."
        }

        require(
            unitPriceUgx <= Long.MAX_VALUE / quantity.toLong()
        ) {
            "Transaction amount is too large."
        }

        return Math.multiplyExact(
            quantity.toLong(),
            unitPriceUgx
        )
    }

    fun validatePayment(
        quantity: Int,
        unitPriceUgx: Long,
        paidUgx: Long
    ): Long {
        val total = total(quantity, unitPriceUgx)

        require(paidUgx in 0L..total) {
            "Payment must be between zero and the total amount."
        }

        return total
    }

    fun summarize(
        transactions: List<LivestockTrade>
    ): LivestockFinanceSummary {
        var sales = 0L
        var purchases = 0L
        var received = 0L
        var paid = 0L
        var receivable = 0L
        var payable = 0L

        transactions.forEach { trade ->
            when (trade.type) {
                "sale" -> {
                    sales = Math.addExact(
                        sales, trade.totalUgx
                    )

                    received = Math.addExact(
                        received, trade.paidUgx
                    )

                    receivable = Math.addExact(
                        receivable, trade.outstandingUgx
                    )
                }

                "purchase" -> {
                    purchases = Math.addExact(
                        purchases, trade.totalUgx
                    )

                    paid = Math.addExact(
                        paid, trade.paidUgx
                    )

                    payable = Math.addExact(
                        payable, trade.outstandingUgx
                    )
                }

                else -> error("Unexpected financial transaction.")
            }
        }

        return LivestockFinanceSummary(
            salesUgx = sales,
            purchasesUgx = purchases,
            receivedUgx = received,
            paidUgx = paid,
            receivableUgx = receivable,
            payableUgx = payable
        )
    }
}


internal data class LivestockTradePayment(
    val requestId: String,
    val eventId: String,
    val amountUgx: Long,
    val paymentAt: Long,
    val createdAt: Long,
    val reference: String,
    val notes: String
)
