package com.agrismart.app

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.DialogProperties
import java.text.DateFormat
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Date
import java.util.UUID
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private fun paymentDateMillis(
    value: String,
    originalTradeAt: Long,
    now: Long
): Long? {
    return try {
        val zone = ZoneId.systemDefault()
        val date = LocalDate.parse(
            value,
            DateTimeFormatter.ISO_LOCAL_DATE
        )
        val today = Instant.ofEpochMilli(now)
            .atZone(zone)
            .toLocalDate()

        if (date.isAfter(today)) {
            return null
        }

        val originalDate = Instant
            .ofEpochMilli(originalTradeAt)
            .atZone(zone)
            .toLocalDate()

        if (date.isBefore(originalDate)) {
            return null
        }

        if (date == today) {
            now
        } else {
            maxOf(
                originalTradeAt,
                date.atStartOfDay(zone)
                    .toInstant()
                    .toEpochMilli()
            )
        }
    } catch (_: Exception) {
        null
    }
}

@Composable
internal fun LivestockPaymentAccount(
    trade: LivestockTrade,
    enabled: Boolean = true,
    onPaymentRecorded: () -> Unit
) {
    val context = LocalContext.current.applicationContext

    var payments by remember(trade.eventId) {
        mutableStateOf(emptyList<LivestockTradePayment>())
    }

    var loading by remember(trade.eventId) {
        mutableStateOf(true)
    }

    var error by remember(trade.eventId) {
        mutableStateOf(false)
    }

    var reload by remember(trade.eventId) {
        mutableIntStateOf(0)
    }

    var open by rememberSaveable(trade.eventId) {
        mutableStateOf(false)
    }

    val formatter = remember {
        DateFormat.getDateTimeInstance(
            DateFormat.MEDIUM,
            DateFormat.SHORT
        )
    }

    LaunchedEffect(
        trade.eventId,
        trade.paidUgx,
        reload
    ) {
        loading = true
        error = false

        try {
            payments = withContext(Dispatchers.IO) {
                LivestockDatabase(context).use { db ->
                    db.tradePaymentHistory(trade.eventId)
                }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            error = true
        } finally {
            loading = false
        }
    }

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        LivestockTradeHistoryDetails(trade)

        Text(
            "Original payment: " +
                formatAgriUgx(trade.initialPaidUgx)
        )

        Text(
            "Subsequent payments: " +
                formatAgriUgx(trade.subsequentPaidUgx)
        )

        if (loading) {
            LinearProgressIndicator(
                modifier = Modifier.fillMaxWidth()
            )
        } else if (error) {
            Text(
                "Unable to load payment history.",
                color = MaterialTheme.colorScheme.error
            )

            TextButton(
                onClick = { reload++ }
            ) {
                Text("Retry")
            }
        } else {
            Text(
                "Payment history (${payments.size})",
                fontWeight = FontWeight.SemiBold
            )

            if (payments.isEmpty()) {
                Text(
                    "No subsequent payments recorded.",
                    style = MaterialTheme.typography.bodySmall
                )
            }

            payments.forEach { payment ->
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = MaterialTheme.shapes.medium,
                    color = MaterialTheme.colorScheme.surfaceVariant
                ) {
                    Column(
                        modifier = Modifier.padding(12.dp),
                        verticalArrangement =
                            Arrangement.spacedBy(4.dp)
                    ) {
                        Text(
                            formatAgriUgx(payment.amountUgx),
                            fontWeight = FontWeight.Bold
                        )

                        Text(
                            formatter.format(
                                Date(payment.paymentAt)
                            ),
                            style = MaterialTheme.typography.bodySmall
                        )

                        if (payment.reference.isNotBlank()) {
                            Text(
                                "Reference: ${payment.reference}"
                            )
                        }

                        if (payment.notes.isNotBlank()) {
                            Text(payment.notes)
                        }
                    }
                }
            }
        }

        if (trade.outstandingUgx > 0L) {
            Button(
                modifier = Modifier.fillMaxWidth(),
                enabled = enabled && !loading && !error,
                onClick = { open = true }
            ) {
                Text(
                    if (trade.type == "sale") {
                        "Record customer payment"
                    } else {
                        "Record supplier payment"
                    }
                )
            }
        } else {
            Text(
                "Account settled",
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.primary
            )
        }
    }

    if (open) {
        LivestockSubsequentPaymentDialog(
            trade = trade,
            onDismiss = { open = false },
            onRecorded = {
                open = false
                reload++
                onPaymentRecorded()
            }
        )
    }
}

@Composable
private fun LivestockSubsequentPaymentDialog(
    trade: LivestockTrade,
    onDismiss: () -> Unit,
    onRecorded: () -> Unit
) {
    val context = LocalContext.current.applicationContext
    val scope = rememberCoroutineScope()
    val sale = trade.type == "sale"

    var amount by rememberSaveable(trade.eventId) {
        mutableStateOf("")
    }

    var date by rememberSaveable(trade.eventId) {
        mutableStateOf(LocalDate.now().toString())
    }

    var reference by rememberSaveable(trade.eventId) {
        mutableStateOf("")
    }

    var notes by rememberSaveable(trade.eventId) {
        mutableStateOf("")
    }

    val requestId = rememberSaveable(trade.eventId) {
        UUID.randomUUID().toString()
    }

    var submittedAt by rememberSaveable(trade.eventId) {
        mutableStateOf(0L)
    }

    var submittedAmount by rememberSaveable(trade.eventId) {
        mutableStateOf(0L)
    }

    var submittedReference by rememberSaveable(trade.eventId) {
        mutableStateOf("")
    }

    var submittedNotes by rememberSaveable(trade.eventId) {
        mutableStateOf("")
    }

    var saving by remember {
        mutableStateOf(false)
    }

    var error by remember {
        mutableStateOf<String?>(null)
    }

    val frozen = submittedAt > 0L

    val parsedAmount = amount.toLongOrNull()

    val validAmount =
        parsedAmount != null &&
        parsedAmount > 0L &&
        parsedAmount <= trade.outstandingUgx

    val validDate = paymentDateMillis(
        date,
        trade.eventAt,
        System.currentTimeMillis()
    ) != null

    val remaining = if (validAmount && parsedAmount != null) {
        trade.outstandingUgx - parsedAmount
    } else {
        trade.outstandingUgx
    }

    AlertDialog(
        onDismissRequest = {
            if (!saving && !frozen) {
                onDismiss()
            }
        },
        properties = DialogProperties(
            dismissOnBackPress = !saving && !frozen,
            dismissOnClickOutside = false
        ),
        title = {
            Text(
                if (sale) {
                    "Collect customer payment"
                } else {
                    "Pay supplier"
                }
            )
        },
        text = {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState()),
                verticalArrangement =
                    Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    "${trade.livestockCode} - " +
                        trade.species.replace("_", " "),
                    fontWeight = FontWeight.Bold
                )

                Text(
                    "Outstanding balance",
                    style = MaterialTheme.typography.bodySmall
                )

                Text(
                    formatAgriUgx(trade.outstandingUgx),
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold
                )

                OutlinedTextField(
                    value = amount,
                    onValueChange = {
                        if (
                            it.length <= 19 &&
                            it.all { character ->
                                character in '0'..'9'
                            }
                        ) {
                            amount = it
                            error = null
                        }
                    },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = !saving && !frozen,
                    singleLine = true,
                    label = {
                        Text(
                            if (sale) {
                                "Amount received"
                            } else {
                                "Amount paid"
                            }
                        )
                    },
                    prefix = { Text("UGX ") },
                    keyboardOptions = KeyboardOptions(
                        keyboardType = KeyboardType.Number
                    ),
                    isError = amount.isNotEmpty() && !validAmount,
                    supportingText = {
                        if (amount.isNotEmpty() && !validAmount) {
                            Text(
                                "Enter a positive amount within " +
                                    "the outstanding balance."
                            )
                        }
                    }
                )

                OutlinedButton(
                    modifier = Modifier.fillMaxWidth(),
                    enabled = !saving && !frozen,
                    onClick = {
                        amount = trade.outstandingUgx.toString()
                        error = null
                    }
                ) {
                    Text("Pay full outstanding balance")
                }

                OutlinedTextField(
                    value = date,
                    onValueChange = {
                        date = it.take(10)
                        error = null
                    },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = !saving && !frozen,
                    singleLine = true,
                    label = { Text("Payment date") },
                    supportingText = {
                        Text(
                            "YYYY-MM-DD. Not before the original " +
                                "transaction or after today."
                        )
                    },
                    isError = !validDate
                )

                OutlinedTextField(
                    value = reference,
                    onValueChange = {
                        reference = it.take(100)
                    },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = !saving && !frozen,
                    singleLine = true,
                    label = { Text("Reference (optional)") }
                )

                OutlinedTextField(
                    value = notes,
                    onValueChange = {
                        notes = it.take(2000)
                    },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = !saving && !frozen,
                    maxLines = 4,
                    label = { Text("Notes (optional)") }
                )

                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = MaterialTheme.colorScheme.primaryContainer,
                    shape = MaterialTheme.shapes.medium
                ) {
                    Column(
                        modifier = Modifier.padding(14.dp)
                    ) {
                        Text("Balance after payment")

                        Text(
                            formatAgriUgx(remaining),
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold
                        )
                    }
                }

                Text(
                    "This records a payment against the existing " +
                        "transaction. Livestock quantity will not change.",
                    style = MaterialTheme.typography.bodySmall
                )

                error?.let {
                    Text(
                        it,
                        color = MaterialTheme.colorScheme.error
                    )
                }

                if (frozen && !saving) {
                    Text(
                        "Retry uses the same payment identifier " +
                            "and submitted details. You may also " +
                            "close and refresh the account before " +
                            "attempting another payment.",
                        style = MaterialTheme.typography.bodySmall
                    )
                }

                if (saving) {
                    LinearProgressIndicator(
                        modifier = Modifier.fillMaxWidth()
                    )
                }
            }
        },
        confirmButton = {
            Button(
                enabled = !saving &&
                    (frozen || (validAmount && validDate)),
                onClick = {
                    if (!saving) {
                        if (!frozen) {
                            val timestamp = paymentDateMillis(
                                date,
                                trade.eventAt,
                                System.currentTimeMillis()
                            )

                            if (
                                timestamp != null &&
                                parsedAmount != null &&
                                validAmount
                            ) {
                                submittedAmount = parsedAmount
                                submittedReference = reference.trim()
                                submittedNotes = notes.trim()
                                submittedAt = timestamp
                            }
                        }

                        if (submittedAt > 0L) {
                            saving = true
                            error = null

                            scope.launch {
                                try {
                                    withContext(Dispatchers.IO) {
                                        LivestockDatabase(context).use {
                                            db ->
                                            db.recordTradePayment(
                                                requestId = requestId,
                                                eventId = trade.eventId,
                                                amountUgx = submittedAmount,
                                                paymentAt = submittedAt,
                                                reference = submittedReference,
                                                notes = submittedNotes
                                            )
                                        }
                                    }

                                    onRecorded()
                                } catch (e: CancellationException) {
                                    throw e
                                } catch (e: IllegalArgumentException) {
                                    error = e.message
                                        ?: "Invalid payment."
                                } catch (_: Exception) {
                                    error =
                                        "Payment could not be confirmed. " +
                                        "Retry or refresh the account."
                                } finally {
                                    saving = false
                                }
                            }
                        }
                    }
                }
            ) {
                Text(
                    when {
                        saving -> "Saving..."
                        frozen -> "Retry payment"
                        sale -> "Record receipt"
                        else -> "Record payment"
                    }
                )
            }
        },
        dismissButton = {
            TextButton(
                enabled = !saving,
                onClick = {
                    if (frozen) {
                        onRecorded()
                    } else {
                        onDismiss()
                    }
                }
            ) {
                Text(
                    if (frozen) "Close and refresh"
                    else "Cancel"
                )
            }
        }
    )
}
