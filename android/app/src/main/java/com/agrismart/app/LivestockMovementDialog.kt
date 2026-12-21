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
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import java.text.DateFormat
import java.util.Date
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private data class MovementOption(
    val key: String,
    val label: String,
    val increase: Boolean
)

private val movementOptions = listOf(
    MovementOption("birth", "Births", true),
    MovementOption("purchase", "Purchased", true),
    MovementOption("arrival", "Arrived", true),
    MovementOption("sale", "Sold", false),
    MovementOption("death", "Died", false),
    MovementOption("slaughter", "Slaughtered", false),
    MovementOption("departure", "Departed", false),
    MovementOption("correction_in", "Correction - add", true),
    MovementOption("correction_out", "Correction - remove", false)
)

private fun movementLabel(key: String): String =
    when (key) {
        "registration" -> "Registered"
        else -> movementOptions.firstOrNull {
            it.key == key
        }?.label ?: key.replace("_", " ")
    }

@Composable
internal fun LivestockMovementDialog(
    animal: LocalLivestock,
    onDismiss: () -> Unit,
    onSaved: () -> Unit
) {
    val context = LocalContext.current.applicationContext
    val scope = rememberCoroutineScope()

    var history by remember(animal.id) {
        mutableStateOf(emptyList<LocalLivestockEvent>())
    }

    var historyLoading by remember(animal.id) {
        mutableStateOf(true)
    }

    var historyError by remember(animal.id) {
        mutableStateOf(false)
    }

    var reload by remember(animal.id) {
        mutableIntStateOf(0)
    }

    var editing by rememberSaveable(animal.id) {
        mutableStateOf(false)
    }

    var selectedKey by rememberSaveable(animal.id) {
        mutableStateOf("")
    }

    var quantity by rememberSaveable(animal.id) {
        mutableStateOf("1")
    }

    var reason by rememberSaveable(animal.id) {
        mutableStateOf("")
    }

    var notes by rememberSaveable(animal.id) {
        mutableStateOf("")
    }

    var saving by remember {
        mutableStateOf(false)
    }

    var confirming by remember {
        mutableStateOf(false)
    }

    var error by remember {
        mutableStateOf<String?>(null)
    }

    var expanded by remember {
        mutableStateOf(false)
    }

    var historyLimit by remember(animal.id) {
        mutableIntStateOf(20)
    }

    var selectedContactId by rememberSaveable(animal.id) {
        mutableStateOf<String?>(null)
    }

    var selectedContactName by rememberSaveable(animal.id) {
        mutableStateOf<String?>(null)
    }

    var unitPrice by rememberSaveable(animal.id) {
        mutableStateOf("")
    }

    var payment by rememberSaveable(animal.id) {
        mutableStateOf("")
    }

    var tradeRequestId by rememberSaveable(animal.id) {
        mutableStateOf(java.util.UUID.randomUUID().toString())
    }

    var financialHistory by remember(animal.id) {
        mutableStateOf(emptyMap<String, LivestockTrade>())
    }

    val formatter = remember {
        DateFormat.getDateTimeInstance(
            DateFormat.MEDIUM,
            DateFormat.SHORT
        )
    }

    val individual = animal.type == "individual"

    val available = movementOptions.filter { option ->
        when {
            individual && option.increase ->
                option.key == "correction_in" &&
                    animal.remaining == 0

            !option.increase ->
                animal.remaining > 0

            else ->
                animal.remaining < 1000000
        }
    }

    val selected = available.firstOrNull {
        it.key == selectedKey
    }

    val amount = quantity.toIntOrNull() ?: 0

    val correction = selectedKey.startsWith("correction_")

    val financial =
        selectedKey == "sale" || selectedKey == "purchase"

    val isSale = selectedKey == "sale"

    val financialTotal = calculateTradeTotal(
        amount,
        unitPrice
    )

    val paymentAmount = payment.toLongOrNull()

    val financialValid =
        !financial ||
        (
            financialTotal != null &&
            paymentAmount != null &&
            paymentAmount in 0L..financialTotal
        )

    val resulting = when {
        selected == null -> animal.remaining.toLong()
        selected.increase -> animal.remaining.toLong() + amount
        else -> animal.remaining.toLong() - amount
    }

    val validAmount =
        amount in 1..1000000 &&
        resulting in 0L..1000000L &&
        (!individual || resulting <= 1L)

    val valid =
        selected != null &&
        validAmount &&
        financialValid &&
        (!correction || reason.isNotBlank()) &&
        reason.length <= 250 &&
        notes.length <= 2000 &&
        !saving &&
        !historyLoading &&
        !historyError

    LaunchedEffect(animal.id, reload) {
        historyLoading = true
        historyError = false

        try {
            val loaded = withContext(Dispatchers.IO) {
                LivestockDatabase(context).use { db ->
                    val events = db.populationHistory(animal.id)

                    val trades = db.financialTransactions()
                        .filter { it.livestockId == animal.id }
                        .associateBy { it.eventId }

                    events to trades
                }
            }

            history = loaded.first
            financialHistory = loaded.second
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            historyError = true
        } finally {
            historyLoading = false
        }
    }

    Dialog(
        onDismissRequest = {
            if (!saving && !confirming) {
                if (editing) {
                    editing = false
                    error = null
                } else {
                    onDismiss()
                }
            }
        },
        properties = DialogProperties(
            usePlatformDefaultWidth = false,
            dismissOnBackPress = !saving,
            dismissOnClickOutside = false
        )
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 12.dp)
                .heightIn(max = 680.dp)
                .imePadding(),
            shape = MaterialTheme.shapes.extraLarge,
            tonalElevation = 6.dp
        ) {
            Column(
                modifier = Modifier
                    .verticalScroll(rememberScrollState())
                    .padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    animal.code,
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold
                )

                Text(
                    animal.species.replace("_", " ")
                        .replaceFirstChar { it.uppercase() } +
                        " | " +
                        if (individual) "Individual" else "Group"
                )

                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = MaterialTheme.colorScheme.primaryContainer,
                    shape = MaterialTheme.shapes.large
                ) {
                    Column(
                        Modifier.padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Text("Current quantity")

                        Text(
                            animal.remaining.toString(),
                            style = MaterialTheme.typography.headlineLarge,
                            fontWeight = FontWeight.Bold
                        )

                        Text("Originally registered: ${animal.initial}")

                        Text(
                            "Sex: " +
                                animal.sex.replaceFirstChar {
                                    it.uppercase()
                                }
                        )
                    }
                }

                if (historyLoading) {
                    LinearProgressIndicator(
                        modifier = Modifier.fillMaxWidth()
                    )
                }

                if (historyError) {
                    Text(
                        "Unable to read movement history.",
                        color = MaterialTheme.colorScheme.error
                    )

                    OutlinedButton(
                        onClick = { reload++ }
                    ) {
                        Text("Retry")
                    }
                }

                if (!editing) {
                    Button(
                        modifier = Modifier.fillMaxWidth(),
                        enabled = !saving &&
                            !historyLoading &&
                            !historyError &&
                            available.isNotEmpty(),
                        onClick = {
                            selectedKey = ""
                            quantity = "1"
                            reason = ""
                            notes = ""
                            unitPrice = ""
                            payment = ""
                            selectedContactId = null
                            selectedContactName = null

                            tradeRequestId =
                                java.util.UUID.randomUUID().toString()
                            error = null
                            editing = true
                        }
                    ) {
                        Text("Record movement")
                    }

                    if (individual) {
                        Text(
                            "Register newborn or purchased animals " +
                                "as separate individual records.",
                            style = MaterialTheme.typography.bodySmall
                        )
                    }

                    HorizontalDivider()

                    Text(
                        "Movement history (${history.size})",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )

                    if (
                        history.isEmpty() &&
                        !historyLoading &&
                        !historyError
                    ) {
                        Text("No movements recorded.")
                    }

                    history.take(historyLimit).forEach { event ->
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            color = MaterialTheme.colorScheme.surfaceVariant,
                            shape = MaterialTheme.shapes.medium
                        ) {
                            Column(
                                Modifier.padding(12.dp),
                                verticalArrangement =
                                    Arrangement.spacedBy(5.dp)
                            ) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement =
                                        Arrangement.SpaceBetween
                                ) {
                                    Text(
                                        movementLabel(event.type),
                                        modifier = Modifier.weight(1f),
                                        fontWeight = FontWeight.SemiBold
                                    )

                                    Text(
                                        if (event.delta > 0) {
                                            "+${event.delta}"
                                        } else {
                                            event.delta.toString()
                                        },
                                        fontWeight = FontWeight.Bold,
                                        color = if (event.delta > 0) {
                                            MaterialTheme.colorScheme.primary
                                        } else {
                                            MaterialTheme.colorScheme.error
                                        }
                                    )
                                }

                                Text(
                                    formatter.format(Date(event.eventAt)),
                                    style = MaterialTheme.typography.bodySmall
                                )

                                val financialRecord =
                                    financialHistory[event.id]

                                if (financialRecord != null) {
                                    LivestockPaymentAccount(
                                        trade = financialRecord,
                                        enabled = !saving &&
                                            !confirming &&
                                            !historyLoading &&
                                            !historyError,
                                        onPaymentRecorded = {
                                            historyLoading = true
                                            reload++
                                        }
                                    )
                                } else if (
                                    event.type == "sale" ||
                                    event.type == "purchase"
                                ) {
                                    Text(
                                        "Financial amount not recorded",
                                        style = MaterialTheme.typography.bodySmall
                                    )
                                }

                                if (event.reason.isNotBlank()) {
                                    Text("Reason: ${event.reason}")
                                }

                                if (event.notes.isNotBlank()) {
                                    Text("Notes: ${event.notes}")
                                }
                            }
                        }
                    }

                    if (history.size > historyLimit) {
                        OutlinedButton(
                            modifier = Modifier.fillMaxWidth(),
                            onClick = { historyLimit += 20 }
                        ) {
                            Text("Show older movements")
                        }
                    }

                    OutlinedButton(
                        modifier = Modifier.fillMaxWidth(),
                        onClick = onDismiss
                    ) {
                        Text("Close")
                    }
                } else {
                    Text(
                        "Record movement",
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.SemiBold
                    )

                    Text("What happened?")

                    Box {
                        OutlinedButton(
                            modifier = Modifier.fillMaxWidth(),
                            enabled = !saving,
                            onClick = { expanded = true }
                        ) {
                            Text(
                                selected?.label ?: "Choose activity"
                            )
                        }

                        DropdownMenu(
                            expanded = expanded,
                            onDismissRequest = { expanded = false }
                        ) {
                            available.forEach { option ->
                                DropdownMenuItem(
                                    text = { Text(option.label) },
                                    onClick = {
                                        if (selectedKey != option.key) {
                                            selectedContactId = null
                                            selectedContactName = null
                                            unitPrice = ""
                                            payment = ""
                                            reason = ""
                                            notes = ""
                                        }

                                        selectedKey = option.key
                                        expanded = false
                                        error = null
                                    }
                                )
                            }
                        }
                    }

                    OutlinedTextField(
                        value = quantity,
                        onValueChange = { value ->
                            if (
                                value.length <= 7 &&
                                value.all { it in '0'..'9' }
                            ) {
                                quantity = value
                                error = null
                            }
                        },
                        modifier = Modifier.fillMaxWidth(),
                        enabled = !saving && !individual,
                        singleLine = true,
                        label = { Text("Quantity") },
                        keyboardOptions = KeyboardOptions(
                            keyboardType = KeyboardType.Number
                        ),
                        isError = selected != null && !validAmount
                    )

                    if (selected != null && !validAmount) {
                        Text(
                            "Enter a valid quantity within the available stock.",
                            color = MaterialTheme.colorScheme.error
                        )
                    }

                    if (financial) {
                        FarmContactSelector(
                            role = if (isSale) "customer" else "supplier",
                            selectedId = selectedContactId,
                            enabled = !saving,
                            onSelected = { id, name ->
                                selectedContactId = id
                                selectedContactName = name
                                error = null
                            }
                        )

                        LivestockFinancialFields(
                            sale = isSale,
                            quantity = amount,
                            unitPrice = unitPrice,
                            payment = payment,
                            enabled = !saving,
                            onPriceChanged = {
                                unitPrice = it
                                error = null
                            },
                            onPaymentChanged = {
                                payment = it
                                error = null
                            }
                        )
                    } else {
                        OutlinedTextField(
                            value = reason,
                            onValueChange = {
                                if (it.length <= 250) {
                                    reason = it
                                    error = null
                                }
                            },
                            modifier = Modifier.fillMaxWidth(),
                            enabled = !saving,
                            label = {
                                Text(
                                    if (correction) {
                                        "Reason (required)"
                                    } else {
                                        "Reason (optional)"
                                    }
                                )
                            },
                            maxLines = 3,
                            supportingText = {
                                Text("${reason.length}/250")
                            }
                        )

                        OutlinedTextField(
                            value = notes,
                            onValueChange = {
                                if (it.length <= 2000) {
                                    notes = it
                                }
                            },
                            modifier = Modifier.fillMaxWidth(),
                            enabled = !saving,
                            label = { Text("Additional notes") },
                            minLines = 2,
                            maxLines = 5,
                            supportingText = {
                                Text("${notes.length}/2000")
                            }
                        )
                    }

                    if (selected != null && validAmount) {
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            color = MaterialTheme.colorScheme.secondaryContainer,
                            shape = MaterialTheme.shapes.large
                        ) {
                            Column(
                                Modifier.padding(16.dp),
                                verticalArrangement =
                                    Arrangement.spacedBy(6.dp)
                            ) {
                                Text("Quantity preview")

                                Text("Before: ${animal.remaining}")

                                Text(
                                    "Change: " +
                                        if (selected.increase) {
                                            "+$amount"
                                        } else {
                                            "-$amount"
                                        }
                                )

                                Text(
                                    "After: $resulting",
                                    style =
                                        MaterialTheme.typography.titleLarge,
                                    fontWeight = FontWeight.Bold
                                )
                            }
                        }
                    }

                    Text(
                        "The current date and time will be recorded.",
                        style = MaterialTheme.typography.bodySmall
                    )

                    error?.let {
                        Text(
                            it,
                            color = MaterialTheme.colorScheme.error
                        )
                    }

                    Button(
                        modifier = Modifier.fillMaxWidth(),
                        enabled = valid,
                        onClick = { confirming = true }
                    ) {
                        Text(
                            if (saving) "Saving..." else "Review movement"
                        )
                    }

                    OutlinedButton(
                        modifier = Modifier.fillMaxWidth(),
                        enabled = !saving,
                        onClick = {
                            editing = false
                            error = null
                        }
                    ) {
                        Text("Cancel")
                    }
                }
            }
        }
    }

    if (confirming && selected != null) {
        AlertDialog(
            onDismissRequest = {
                if (!saving) confirming = false
            },
            title = {
                Text("Confirm movement")
            },
            text = {
                Column(
                    Modifier.verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Text("Livestock: ${animal.code}")
                    Text("Activity: ${selected.label}")
                    Text("Quantity: $amount")

                    if (financial) {
                        Text(
                            (if (isSale) "Customer: " else "Supplier: ") +
                                (selectedContactName ?: "Unassigned")
                        )

                        if (
                            selectedContactId == null &&
                            financialTotal != null &&
                            paymentAmount != null &&
                            paymentAmount < financialTotal
                        ) {
                            Text(
                                "This balance will not be associated " +
                                    "with a named contact.",
                                color = MaterialTheme.colorScheme.error
                            )
                        }
                    }
                    Text("Current quantity: ${animal.remaining}")

                    Text(
                        "New quantity: $resulting",
                        fontWeight = FontWeight.Bold
                    )

                    if (
                        financial &&
                        financialTotal != null &&
                        paymentAmount != null
                    ) {
                        HorizontalDivider()

                        Text(
                            "Unit price: " +
                                formatAgriUgx(
                                    unitPrice.toLongOrNull() ?: 0L
                                )
                        )

                        Text(
                            if (isSale) {
                                "Total sale: " +
                                    formatAgriUgx(financialTotal)
                            } else {
                                "Total purchase: " +
                                    formatAgriUgx(financialTotal)
                            },
                            fontWeight = FontWeight.Bold
                        )

                        Text(
                            if (isSale) {
                                "Received: " +
                                    formatAgriUgx(paymentAmount)
                            } else {
                                "Paid: " +
                                    formatAgriUgx(paymentAmount)
                            }
                        )

                        LivestockPaymentPreview(
                            sale = isSale,
                            total = financialTotal,
                            paid = paymentAmount
                        )
                    }

                    if (reason.isNotBlank()) {
                        Text("Reason: ${reason.trim()}")
                    }

                    if (notes.isNotBlank()) {
                        Text("Notes: ${notes.trim()}")
                    }

                    Text("This movement will be saved in your history.")
                }
            },
            confirmButton = {
                Button(
                    enabled = valid,
                    onClick = {
                        if (!saving && valid) {
                            saving = true
                            error = null

                            val eventType = selected.key
                            val eventQuantity = amount
                            val eventReason = reason.trim()
                            val eventNotes = notes.trim()
                            val financialEvent = financial
                            val requestKey = tradeRequestId
                            val confirmedContact = selectedContactId
                            val confirmedPrice = unitPrice.toLongOrNull()
                            val confirmedPayment = payment.toLongOrNull()

                            scope.launch {
                                try {
                                    withContext(Dispatchers.IO) {
                                        LivestockDatabase(context).use { db ->
                                            if (financialEvent) {
                                                db.recordTrade(
                                                    requestId = requestKey,
                                                    livestockId = animal.id,
                                                    type = eventType,
                                                    quantity = eventQuantity,
                                                    unitPriceUgx = requireNotNull(
                                                        confirmedPrice
                                                    ),
                                                    paidUgx = requireNotNull(
                                                        confirmedPayment
                                                    ),
                                                    contactId = confirmedContact
                                                )
                                            } else {
                                                db.recordPopulationEvent(
                                                    livestockId = animal.id,
                                                    eventType = eventType,
                                                    quantity = eventQuantity,
                                                    reason = eventReason,
                                                    notes = eventNotes
                                                )
                                            }

                                            Unit
                                        }
                                    }

                                    confirming = false
                                    onSaved()
                                } catch (e: CancellationException) {
                                    throw e
                                } catch (e: IllegalArgumentException) {
                                    confirming = false
                                    error = e.message ?:
                                        "Invalid livestock movement."
                                } catch (e: Exception) {
                                    confirming = false
                                    error =
                                        "Unable to confirm the save. " +
                                        "Check history before retrying."
                                } finally {
                                    saving = false
                                }
                            }
                        }
                    }
                ) {
                    Text(if (saving) "Saving..." else "Confirm and save")
                }
            },
            dismissButton = {
                TextButton(
                    enabled = !saving,
                    onClick = { confirming = false }
                ) {
                    Text("Go back")
                }
            }
        )
    }
}
