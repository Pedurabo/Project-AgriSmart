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

internal data class FarmContact(
    val id: String,
    val role: String,
    val name: String,
    val phone: String,
    val location: String
)

private data class ContactAccount(
    val contact: FarmContact,
    val trades: List<LivestockTrade>,
    val outstanding: Long
)

@Composable
internal fun FarmContactsButton(
    enabled: Boolean = true
) {
    var open by rememberSaveable {
        mutableStateOf(false)
    }

    OutlinedButton(
        modifier = Modifier.fillMaxWidth(),
        enabled = enabled,
        onClick = { open = true }
    ) {
        Text("Customers and suppliers")
    }

    if (open) {
        FarmContactsDialog(
            onDismiss = { open = false }
        )
    }
}

@Composable
internal fun FarmContactSelector(
    role: String,
    selectedId: String?,
    enabled: Boolean,
    onSelected: (String?, String?) -> Unit
) {
    val context = LocalContext.current.applicationContext

    var contacts by remember(role) {
        mutableStateOf(emptyList<FarmContact>())
    }

    var expanded by remember {
        mutableStateOf(false)
    }

    var loading by remember(role) {
        mutableStateOf(true)
    }

    var loadError by remember(role) {
        mutableStateOf(false)
    }

    var creating by remember {
        mutableStateOf(false)
    }

    var reload by remember {
        mutableIntStateOf(0)
    }

    LaunchedEffect(role, reload) {
        loading = true
        loadError = false

        try {
            contacts = withContext(Dispatchers.IO) {
                LivestockDatabase(context).use {
                    it.contacts().filter { item ->
                        item.role == role
                    }
                }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            loadError = true
        } finally {
            loading = false
        }
    }

    val selected = contacts.firstOrNull {
        it.id == selectedId
    }

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        Text(
            if (role == "customer") "Customer" else "Supplier",
            fontWeight = FontWeight.SemiBold
        )

        Box {
            OutlinedButton(
                modifier = Modifier.fillMaxWidth(),
                enabled = enabled && !loading && !loadError,
                onClick = { expanded = true }
            ) {
                Text(
                    when {
                        loading -> "Loading contacts..."
                        selected != null -> selected.name
                        else -> "Select contact (optional)"
                    }
                )
            }

            DropdownMenu(
                expanded = expanded,
                onDismissRequest = { expanded = false }
            ) {
                DropdownMenuItem(
                    text = { Text("No contact selected") },
                    onClick = {
                        onSelected(null, null)
                        expanded = false
                    }
                )

                contacts.forEach { contact ->
                    DropdownMenuItem(
                        text = {
                            Column {
                                Text(contact.name)

                                if (contact.phone.isNotBlank()) {
                                    Text(
                                        contact.phone,
                                        style =
                                            MaterialTheme.typography.bodySmall
                                    )
                                }
                            }
                        },
                        onClick = {
                            onSelected(contact.id, contact.name)
                            expanded = false
                        }
                    )
                }
            }
        }

        if (loadError) {
            Text(
                "Unable to load contacts.",
                color = MaterialTheme.colorScheme.error
            )

            TextButton(
                enabled = enabled,
                onClick = { reload++ }
            ) {
                Text("Retry")
            }
        }

        TextButton(
            enabled = enabled,
            onClick = { creating = true }
        ) {
            Text(
                if (role == "customer") {
                    "Add new customer"
                } else {
                    "Add new supplier"
                }
            )
        }

        if (selectedId == null) {
            Text(
                "Select a contact to associate an outstanding balance.",
                style = MaterialTheme.typography.bodySmall
            )
        }
    }

    if (creating) {
        NewFarmContactDialog(
            role = role,
            onDismiss = { creating = false },
            onCreated = { id, name ->
                creating = false
                onSelected(id, name)
                reload++
            }
        )
    }
}

@Composable
private fun NewFarmContactDialog(
    role: String,
    onDismiss: () -> Unit,
    onCreated: (String, String) -> Unit
) {
    val context = LocalContext.current.applicationContext
    val scope = rememberCoroutineScope()

    var name by rememberSaveable { mutableStateOf("") }
    var phone by rememberSaveable { mutableStateOf("") }
    var location by rememberSaveable { mutableStateOf("") }
    var saving by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    AlertDialog(
        onDismissRequest = {
            if (!saving) onDismiss()
        },
        title = {
            Text(
                if (role == "customer") "Add customer"
                else "Add supplier"
            )
        },
        text = {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                OutlinedTextField(
                    value = name,
                    onValueChange = {
                        name = it.take(100)
                        error = null
                    },
                    label = { Text("Full name or business") },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = !saving,
                    singleLine = true
                )

                OutlinedTextField(
                    value = phone,
                    onValueChange = {
                        phone = it.take(30)
                        error = null
                    },
                    label = { Text("Telephone (optional)") },
                    modifier = Modifier.fillMaxWidth(),
                    keyboardOptions = KeyboardOptions(
                        keyboardType = KeyboardType.Phone
                    ),
                    enabled = !saving,
                    singleLine = true
                )

                OutlinedTextField(
                    value = location,
                    onValueChange = {
                        location = it.take(150)
                        error = null
                    },
                    label = { Text("Location (optional)") },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = !saving,
                    maxLines = 3
                )

                error?.let {
                    Text(
                        it,
                        color = MaterialTheme.colorScheme.error
                    )
                }
            }
        },
        confirmButton = {
            Button(
                enabled = !saving && name.isNotBlank(),
                onClick = {
                    if (!saving) {
                        saving = true
                        error = null

                        val savedName = name.trim()
                        val savedPhone = phone.trim()
                        val savedLocation = location.trim()

                        scope.launch {
                            try {
                                val id = withContext(Dispatchers.IO) {
                                    LivestockDatabase(context).use {
                                        it.createContact(
                                            role,
                                            savedName,
                                            savedPhone,
                                            savedLocation
                                        )
                                    }
                                }

                                onCreated(id, savedName)
                            } catch (e: CancellationException) {
                                throw e
                            } catch (e: IllegalArgumentException) {
                                error = e.message ?: "Invalid contact."
                            } catch (e: Exception) {
                                error = "Unable to save contact."
                            } finally {
                                saving = false
                            }
                        }
                    }
                }
            ) {
                Text(if (saving) "Saving..." else "Save contact")
            }
        },
        dismissButton = {
            TextButton(
                enabled = !saving,
                onClick = onDismiss
            ) {
                Text("Cancel")
            }
        }
    )
}

@Composable
private fun FarmContactsDialog(
    onDismiss: () -> Unit
) {
    val context = LocalContext.current.applicationContext

    var accounts by remember {
        mutableStateOf(emptyList<ContactAccount>())
    }

    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf<String?>(null) }
    var search by rememberSaveable { mutableStateOf("") }
    var role by rememberSaveable { mutableStateOf("customer") }

    var selectedId by rememberSaveable {
        mutableStateOf<String?>(null)
    }

    var creating by remember { mutableStateOf(false) }
    var reload by remember { mutableIntStateOf(0) }

    val formatter = remember {
        DateFormat.getDateTimeInstance(
            DateFormat.MEDIUM,
            DateFormat.SHORT
        )
    }

    LaunchedEffect(reload) {
        loading = true
        error = null

        try {
            accounts = withContext(Dispatchers.IO) {
                LivestockDatabase(context).use { db ->
                    val contacts = db.contacts()
                    val links = db.contactTradeLinks()
                    val trades = db.financialTransactions()

                    val grouped = trades.groupBy {
                        links[it.eventId]
                    }

                    contacts.map { contact ->
                        val history = grouped[contact.id].orEmpty()

                        val balance = history.fold(0L) { sum, trade ->
                            Math.addExact(sum, trade.outstandingUgx)
                        }

                        ContactAccount(
                            contact = contact,
                            trades = history,
                            outstanding = balance
                        )
                    }
                }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = "Unable to load contact accounts."
        } finally {
            loading = false
        }
    }

    val selected = accounts.firstOrNull {
        it.contact.id == selectedId
    }

    val visible = accounts.filter {
        it.contact.role == role &&
            (
                it.contact.name.contains(search, true) ||
                it.contact.phone.contains(search, true) ||
                it.contact.location.contains(search, true)
            )
    }

    Dialog(
        onDismissRequest = {
            if (selectedId != null) selectedId = null
            else onDismiss()
        },
        properties = DialogProperties(
            usePlatformDefaultWidth = false
        )
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .padding(12.dp)
                .heightIn(max = 700.dp)
                .imePadding(),
            shape = MaterialTheme.shapes.extraLarge
        ) {
            Column(
                modifier = Modifier
                    .verticalScroll(rememberScrollState())
                    .padding(18.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    selected?.contact?.name ?: "Contacts",
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold
                )

                if (loading) {
                    LinearProgressIndicator(
                        modifier = Modifier.fillMaxWidth()
                    )
                }

                error?.let {
                    Text(
                        it,
                        color = MaterialTheme.colorScheme.error
                    )

                    OutlinedButton(onClick = { reload++ }) {
                        Text("Retry")
                    }
                }

                if (selected == null) {
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        FilterChip(
                            selected = role == "customer",
                            onClick = {
                                role = "customer"
                                search = ""
                            },
                            label = { Text("Customers") }
                        )

                        FilterChip(
                            selected = role == "supplier",
                            onClick = {
                                role = "supplier"
                                search = ""
                            },
                            label = { Text("Suppliers") }
                        )
                    }

                    OutlinedTextField(
                        value = search,
                        onValueChange = { search = it },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("Search contacts") },
                        singleLine = true
                    )

                    Button(
                        modifier = Modifier.fillMaxWidth(),
                        enabled = !loading,
                        onClick = { creating = true }
                    ) {
                        Text(
                            if (role == "customer") "Add customer"
                            else "Add supplier"
                        )
                    }

                    if (
                        visible.isEmpty() &&
                        !loading &&
                        error == null
                    ) {
                        Text(
                            if (search.isBlank()) {
                                "No contacts registered yet."
                            } else {
                                "No matching contacts."
                            }
                        )
                    }

                    visible.forEach { account ->
                        Card(
                            modifier = Modifier.fillMaxWidth(),
                            onClick = {
                                selectedId = account.contact.id
                            }
                        ) {
                            Column(
                                modifier = Modifier.padding(14.dp),
                                verticalArrangement =
                                    Arrangement.spacedBy(5.dp)
                            ) {
                                Text(
                                    account.contact.name,
                                    fontWeight = FontWeight.Bold
                                )

                                if (account.contact.phone.isNotBlank()) {
                                    Text(account.contact.phone)
                                }

                                if (account.contact.location.isNotBlank()) {
                                    Text(account.contact.location)
                                }

                                Text(
                                    if (role == "customer") {
                                        "Owes you: " +
                                            formatAgriUgx(account.outstanding)
                                    } else {
                                        "You owe: " +
                                            formatAgriUgx(account.outstanding)
                                    },
                                    fontWeight = FontWeight.SemiBold
                                )
                            }
                        }
                    }
                } else {
                    val contact = selected.contact

                    Text(
                        if (contact.role == "customer") {
                            "Customer account"
                        } else {
                            "Supplier account"
                        }
                    )

                    if (contact.phone.isNotBlank()) {
                        Text("Telephone: ${contact.phone}")
                    }

                    if (contact.location.isNotBlank()) {
                        Text("Location: ${contact.location}")
                    }

                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        color = MaterialTheme.colorScheme.primaryContainer,
                        shape = MaterialTheme.shapes.large
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp)
                        ) {
                            Text(
                                if (contact.role == "customer") {
                                    "Amount owed to you"
                                } else {
                                    "Amount you owe"
                                }
                            )

                            Text(
                                formatAgriUgx(selected.outstanding),
                                style = MaterialTheme.typography.titleLarge,
                                fontWeight = FontWeight.Bold
                            )
                        }
                    }

                    FinancialDocumentsButton(
                        contactId = contact.id,
                        enabled = !loading && error == null
                    )

                    Text(
                        "Transactions (${selected.trades.size})",
                        fontWeight = FontWeight.Bold
                    )

                    if (selected.trades.isEmpty()) {
                        Text("No linked transactions yet.")
                    }

                    selected.trades.forEach { trade ->
                        Card(
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(
                                modifier = Modifier.padding(14.dp),
                                verticalArrangement =
                                    Arrangement.spacedBy(6.dp)
                            ) {
                                Text(
                                    "${trade.livestockCode} - ${trade.species}",
                                    fontWeight = FontWeight.Bold
                                )

                                Text("Quantity: ${trade.quantity}")
                                Text(formatter.format(Date(trade.eventAt)))

                                LivestockPaymentAccount(
                                    trade = trade,
                                    enabled = !loading && error == null,
                                    onPaymentRecorded = {
                                        loading = true
                                        reload++
                                    }
                                )
                            }
                        }
                    }
                }

                OutlinedButton(
                    modifier = Modifier.fillMaxWidth(),
                    onClick = {
                        if (selectedId != null) selectedId = null
                        else onDismiss()
                    }
                ) {
                    Text(if (selectedId != null) "Back" else "Close")
                }
            }
        }
    }

    if (creating) {
        NewFarmContactDialog(
            role = role,
            onDismiss = { creating = false },
            onCreated = { _, _ ->
                creating = false
                search = ""
                reload++
            }
        )
    }
}
