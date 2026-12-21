package com.agrismart.app

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import java.text.NumberFormat
import java.util.Locale

internal fun formatAgriUgx(amount: Long): String =
    "UGX " + NumberFormat
        .getIntegerInstance(Locale.US)
        .format(amount)

internal fun calculateTradeTotal(
    quantity: Int,
    unitPrice: String
): Long? {
    val price = unitPrice.toLongOrNull() ?: return null

    return try {
        LivestockMoney.total(quantity, price)
    } catch (_: IllegalArgumentException) {
        null
    } catch (_: ArithmeticException) {
        null
    }
}

internal fun tradePaymentLabel(
    total: Long,
    paid: Long
): String = when {
    paid == 0L -> "Unpaid"
    paid == total -> "Fully paid"
    else -> "Partially paid"
}

@Composable
internal fun LivestockFinancialFields(
    sale: Boolean,
    quantity: Int,
    unitPrice: String,
    payment: String,
    enabled: Boolean,
    onPriceChanged: (String) -> Unit,
    onPaymentChanged: (String) -> Unit
) {
    val total = calculateTradeTotal(
        quantity,
        unitPrice
    )

    val paid = payment.toLongOrNull()

    val validPayment =
        total != null &&
        paid != null &&
        paid in 0L..total

    val priceInvalid =
        unitPrice.isNotEmpty() &&
        quantity > 0 &&
        total == null

    val paymentInvalid =
        payment.isNotEmpty() &&
        (
            paid == null ||
            (total != null && paid > total)
        )

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        HorizontalDivider()

        Text(
            if (sale) "Sale details" else "Purchase details",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold
        )

        Text(
            "All amounts are in Uganda shillings.",
            style = MaterialTheme.typography.bodySmall
        )

        OutlinedTextField(
            value = unitPrice,
            onValueChange = { value ->
                if (
                    value.length <= 19 &&
                    value.all { it in '0'..'9' }
                ) {
                    onPriceChanged(value)
                }
            },
            label = {
                Text(
                    if (sale) {
                        "Selling price per animal"
                    } else {
                        "Purchase price per animal"
                    }
                )
            },
            prefix = { Text("UGX ") },
            supportingText = {
                if (priceInvalid) {
                    Text("Enter a valid positive unit price.")
                } else {
                    unitPrice.toLongOrNull()?.let {
                        Text(formatAgriUgx(it))
                    } ?: Text("Whole shillings only")
                }
            },
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Number
            ),
            modifier = Modifier.fillMaxWidth(),
            enabled = enabled,
            singleLine = true,
            isError = priceInvalid
        )

        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = MaterialTheme.shapes.large,
            color = MaterialTheme.colorScheme.primaryContainer
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Text(
                    if (sale) {
                        "Total sale"
                    } else {
                        "Total purchase"
                    }
                )

                Text(
                    total?.let { formatAgriUgx(it) }
                        ?: "Enter price and quantity",
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold
                )
            }
        }

        OutlinedTextField(
            value = payment,
            onValueChange = { value ->
                if (
                    value.length <= 19 &&
                    value.all { it in '0'..'9' }
                ) {
                    onPaymentChanged(value)
                }
            },
            label = {
                Text(
                    if (sale) "Amount received"
                    else "Amount paid"
                )
            },
            prefix = { Text("UGX ") },
            supportingText = {
                when {
                    paymentInvalid ->
                        Text("Payment cannot exceed the total.")

                    payment.isEmpty() ->
                        Text("Enter zero if unpaid.")

                    else ->
                        Text(formatAgriUgx(paid ?: 0L))
                }
            },
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Number
            ),
            modifier = Modifier.fillMaxWidth(),
            enabled = enabled,
            singleLine = true,
            isError = paymentInvalid
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            OutlinedButton(
                onClick = {
                    total?.let {
                        onPaymentChanged(it.toString())
                    }
                },
                modifier = Modifier.weight(1f),
                enabled = enabled && total != null
            ) {
                Text("Fully paid")
            }

            OutlinedButton(
                onClick = {
                    onPaymentChanged("0")
                },
                modifier = Modifier.weight(1f),
                enabled = enabled
            ) {
                Text("Unpaid")
            }
        }

        if (validPayment && total != null && paid != null) {
            LivestockPaymentPreview(
                sale = sale,
                total = total,
                paid = paid
            )
        }
    }
}

@Composable
internal fun LivestockPaymentPreview(
    sale: Boolean,
    total: Long,
    paid: Long
) {
    val outstanding = total - paid

    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = if (outstanding == 0L) {
            MaterialTheme.colorScheme.primaryContainer
        } else {
            MaterialTheme.colorScheme.tertiaryContainer
        },
        shape = MaterialTheme.shapes.large
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Text(
                if (sale) {
                    "Customer balance"
                } else {
                    "Supplier balance"
                }
            )

            Text(
                formatAgriUgx(outstanding),
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold
            )

            Text(
                tradePaymentLabel(total, paid),
                fontWeight = FontWeight.SemiBold
            )
        }
    }
}

@Composable
internal fun LivestockTradeHistoryDetails(
    trade: LivestockTrade
) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        HorizontalDivider()

        Text("Unit price: ${formatAgriUgx(trade.unitPriceUgx)}")

        Text(
            "Total: ${formatAgriUgx(trade.totalUgx)}",
            fontWeight = FontWeight.Bold
        )

        Text(
            if (trade.type == "sale") {
                "Received: ${formatAgriUgx(trade.paidUgx)}"
            } else {
                "Paid: ${formatAgriUgx(trade.paidUgx)}"
            }
        )

        Text(
            "Balance: ${formatAgriUgx(trade.outstandingUgx)}",
            fontWeight = FontWeight.SemiBold
        )

        Text(
            tradePaymentLabel(
                trade.totalUgx,
                trade.paidUgx
            ),
            color = MaterialTheme.colorScheme.primary,
            fontWeight = FontWeight.SemiBold
        )
    }
}
