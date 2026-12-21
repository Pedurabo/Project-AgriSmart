package com.agrismart.app

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import java.io.File
import java.time.LocalDate
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@Composable
internal fun FinancialDocumentsButton(
    contactId: String,
    enabled: Boolean = true
) {
    var open by rememberSaveable(contactId) {
        mutableStateOf(false)
    }

    OutlinedButton(
        modifier = Modifier.fillMaxWidth(),
        enabled = enabled,
        onClick = { open = true }
    ) {
        Text("Statements and receipts")
    }

    if (open) {
        FinancialDocumentsDialog(
            contactId = contactId,
            onDismiss = { open = false }
        )
    }
}

@Composable
private fun FinancialDocumentsDialog(
    contactId: String,
    onDismiss: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var account by remember {
        mutableStateOf<DocumentAccount?>(null)
    }

    var loading by remember { mutableStateOf(true) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    var file by remember { mutableStateOf<File?>(null) }

    var from by rememberSaveable {
        mutableStateOf(
            LocalDate.now().withDayOfMonth(1).toString()
        )
    }

    var to by rememberSaveable {
        mutableStateOf(LocalDate.now().toString())
    }

    var mode by rememberSaveable {
        mutableStateOf("statement")
    }

    var paymentId by rememberSaveable {
        mutableStateOf<String?>(null)
    }

    LaunchedEffect(contactId) {
        try {
            account = withContext(Dispatchers.IO) {
                LivestockDatabase(
                    context.applicationContext
                ).use {
                    it.documentAccount(contactId)
                }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = "Unable to load this contact's financial records."
        } finally {
            loading = false
        }
    }

    val current = account

    val period = remember(from, to) {
        runCatching {
            DocumentPeriod.dates(from, to)
        }.getOrNull()
    }

    val statement = remember(current, period) {
        if (current != null && period != null) {
            runCatching {
                FinancialDocumentEngine.statement(current, period)
            }.getOrNull()
        } else null
    }

    val payments = current?.entries.orEmpty()
        .filter { it.payment > 0L }
        .asReversed()

    AlertDialog(
        onDismissRequest = {
            if (!busy) onDismiss()
        },
        title = { Text("Statements and receipts") },
        text = {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(max = 560.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                if (loading || busy) {
                    LinearProgressIndicator(
                        modifier = Modifier.fillMaxWidth()
                    )
                }

                current?.let {
                    Text(
                        it.farmName,
                        style = MaterialTheme.typography.titleMedium
                    )

                    Text(it.contact.name)
                }

                Row(
                    horizontalArrangement =
                        Arrangement.spacedBy(6.dp)
                ) {
                    FilterChip(
                        selected = mode == "statement",
                        onClick = {
                            mode = "statement"
                            file = null
                        },
                        enabled = !busy,
                        label = { Text("Statement") }
                    )

                    FilterChip(
                        selected = mode == "receipt",
                        onClick = {
                            mode = "receipt"
                            file = null
                        },
                        enabled = !busy,
                        label = { Text("Receipt") }
                    )
                }

                if (mode == "statement") {
                    OutlinedTextField(
                        value = from,
                        onValueChange = {
                            from = it
                            file = null
                        },
                        enabled = !busy,
                        label = { Text("From YYYY-MM-DD") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )

                    OutlinedTextField(
                        value = to,
                        onValueChange = {
                            to = it
                            file = null
                        },
                        enabled = !busy,
                        label = { Text("To YYYY-MM-DD") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )

                    if (period == null) {
                        Text(
                            "Enter a valid date range ending no later than today.",
                            color = MaterialTheme.colorScheme.error
                        )
                    }

                    statement?.let {
                        Text("Opening: ${formatAgriUgx(it.opening)}")
                        Text("Charges: ${formatAgriUgx(it.charges)}")
                        Text("Payments: ${formatAgriUgx(it.payments)}")

                        Text(
                            "Closing: ${formatAgriUgx(it.closing)}",
                            style = MaterialTheme.typography.titleMedium
                        )

                        Text("${it.lines.size} ledger entries")
                    }
                } else {
                    if (payments.isEmpty()) {
                        Text("No recorded payments available.")
                    }

                    payments.forEach { payment ->
                        OutlinedButton(
                            modifier = Modifier.fillMaxWidth(),
                            enabled = !busy,
                            onClick = {
                                paymentId = payment.id
                                file = null
                            }
                        ) {
                            Column {
                                Text(
                                    if (paymentId == payment.id) {
                                        "Selected payment"
                                    } else {
                                        payment.description
                                    }
                                )

                                Text(
                                    FinancialDocumentEngine.date(payment.at)
                                )

                                Text(formatAgriUgx(payment.payment))

                                if (payment.reference.isNotBlank()) {
                                    Text(payment.reference)
                                }
                            }
                        }
                    }
                }

                Button(
                    modifier = Modifier.fillMaxWidth(),
                    enabled = current != null &&
                        !loading && !busy &&
                        if (mode == "statement") {
                            statement != null
                        } else {
                            payments.any { it.id == paymentId }
                        },
                    onClick = {
                        val selected = current ?: return@Button
                        val selectedMode = mode
                        val selectedPeriod = period
                        val selectedPayment = paymentId

                        busy = true
                        error = null
                        file = null

                        scope.launch {
                            try {
                                file = withContext(Dispatchers.IO) {
                                    val fresh = LivestockDatabase(
                                        context.applicationContext
                                    ).use {
                                        it.documentAccount(contactId)
                                    }

                                    require(
                                        fresh.farmId == selected.farmId
                                    )

                                    if (selectedMode == "statement") {
                                        FinancialDocumentPdf.statement(
                                            context.applicationContext,
                                            FinancialDocumentEngine.statement(
                                                fresh,
                                                requireNotNull(selectedPeriod)
                                            )
                                        )
                                    } else {
                                        FinancialDocumentPdf.receipt(
                                            context.applicationContext,
                                            fresh,
                                            requireNotNull(selectedPayment)
                                        )
                                    }
                                }
                            } catch (e: CancellationException) {
                                throw e
                            } catch (e: Exception) {
                                error = "Unable to generate document."
                            } finally {
                                busy = false
                            }
                        }
                    }
                ) {
                    Text("Generate offline PDF")
                }

                file?.let { document ->
                    Text(
                        "PDF ready. Review the intended recipient before sharing."
                    )

                    OutlinedButton(
                        modifier = Modifier.fillMaxWidth(),
                        onClick = {
                            try {
                                FinancialDocumentActions.share(
                                    context, document
                                )
                            } catch (e: Exception) {
                                error = "No compatible sharing application."
                            }
                        }
                    ) {
                        Text("Share PDF")
                    }

                    OutlinedButton(
                        modifier = Modifier.fillMaxWidth(),
                        onClick = {
                            try {
                                FinancialDocumentActions.print(
                                    context, document
                                )
                            } catch (e: Exception) {
                                error = "Printing is unavailable."
                            }
                        }
                    ) {
                        Text("Print / Save as PDF")
                    }
                }

                error?.let {
                    Text(
                        it,
                        color = MaterialTheme.colorScheme.error
                    )
                }

                Text(
                    "Document generation does not record or modify payments.",
                    style = MaterialTheme.typography.bodySmall
                )
            }
        },
        confirmButton = {
            TextButton(
                enabled = !busy,
                onClick = onDismiss
            ) {
                Text("Close")
            }
        }
    )
}
