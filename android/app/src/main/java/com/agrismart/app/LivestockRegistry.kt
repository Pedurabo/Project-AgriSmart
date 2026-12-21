package com.agrismart.app

import android.database.sqlite.SQLiteConstraintException
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private fun displayName(value: String): String =
    when (value) {
        "pig" -> "Pigs"
        "goat" -> "Goats"
        "batch" -> "Group / batch"
        else -> value.replaceFirstChar { it.uppercase() }
    }

@Composable
internal fun LivestockRegistryScreen() {
    val context = LocalContext.current.applicationContext
    val scope = rememberCoroutineScope()

    var farmName by remember { mutableStateOf<String?>(null) }
    var animals by remember {
        mutableStateOf(emptyList<LocalLivestock>())
    }

    var loading by remember { mutableStateOf(true) }
    var loadFailed by remember { mutableStateOf(false) }
    var saving by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var refreshKey by remember { mutableIntStateOf(0) }

    var farmInput by rememberSaveable { mutableStateOf("") }
    var search by rememberSaveable { mutableStateOf("") }
    var filter by rememberSaveable { mutableStateOf("all") }
    var registering by rememberSaveable { mutableStateOf(false) }
    var selected by rememberSaveable {
        mutableStateOf<String?>(null)
    }

    suspend fun refresh() {
        val result = withContext(Dispatchers.IO) {
            LivestockDatabase(context).use { db ->
                db.farmName() to db.animals()
            }
        }

        farmName = result.first
        animals = result.second
    }

    LaunchedEffect(refreshKey) {
        loading = true
        loadFailed = false
        error = null

        try {
            refresh()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            loadFailed = true
            error = "Unable to read local storage."
        } finally {
            loading = false
        }
    }

    if (loading) {
        Column(Modifier.padding(24.dp)) {
            CircularProgressIndicator()
            Text("Opening local workspace...")
        }
        return
    }

    if (loadFailed) {
        Column(
            Modifier.padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                error ?: "Local storage unavailable.",
                color = MaterialTheme.colorScheme.error
            )
            Button(onClick = { refreshKey++ }) {
                Text("Retry")
            }
        }
        return
    }

    if (farmName == null) {
        Column(
            Modifier.fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text(
                "Create your farm",
                style = MaterialTheme.typography.headlineMedium
            )

            Text(
                "Development workspace. Use synthetic records only. " +
                    "Records remain on this device."
            )

            OutlinedTextField(
                value = farmInput,
                onValueChange = { farmInput = it.take(100) },
                label = { Text("Farm name") },
                modifier = Modifier.fillMaxWidth(),
                enabled = !saving,
                singleLine = true
            )

            error?.let {
                Text(it,color = MaterialTheme.colorScheme.error)
            }

            Button(
                modifier = Modifier.fillMaxWidth(),
                enabled = !saving && farmInput.isNotBlank(),
                onClick = {
                    saving = true
                    error = null
                    val name = farmInput

                    scope.launch {
                        try {
                            withContext(Dispatchers.IO) {
                                LivestockDatabase(context).use {
                                    it.createFarm(name)
                                }
                            }
                            refresh()
                        } catch (e: CancellationException) {
                            throw e
                        } catch (e: Exception) {
                            error = "Unable to create or refresh farm."
                        } finally {
                            saving = false
                        }
                    }
                }
            ) {
                Text(if (saving) "Creating..." else "Create farm")
            }
        }
        return
    }

    val visible = animals.filter {
        (filter == "all" || it.type == filter) &&
            (
                it.code.contains(search,ignoreCase = true) ||
                displayName(it.species).contains(
                    search,ignoreCase = true
                )
            )
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Text(
                farmName.orEmpty(),
                style = MaterialTheme.typography.headlineSmall
            )
            Text("Active farm - stored on this phone")

            FarmContactsButton(
                enabled = !saving
            )

            FarmManagementButton(
                enabled = !saving,
                onChanged = {
                    selected = null
                    registering = false
                    search = ""
                    filter = "all"
                    animals = emptyList()
                    farmName = null
                    error = null
                    loading = true
                    refreshKey++
                }
            )
        }

        item {
            Card(Modifier.fillMaxWidth()) {
                Column(
                    Modifier.padding(18.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        animals.sumOf {
                            it.remaining.toLong()
                        }.toString(),
                        style = MaterialTheme.typography.headlineLarge
                    )

                    Text("Total livestock")

                    LivestockDatabase.SPECIES.forEach { species ->
                        val count = animals.filter {
                            it.species == species
                        }.sumOf { it.remaining.toLong() }

                        Text("${displayName(species)}: $count")
                    }

                    Text(
                        "${animals.count { it.type == "individual" }} individuals"
                    )

                    Text(
                        "${animals.count { it.type == "batch" }} groups"
                    )
                }
            }
        }

        item {
            Button(
                modifier = Modifier.fillMaxWidth(),
                enabled = !saving,
                onClick = {
                    error = null
                    registering = true
                }
            ) {
                Text("Register livestock")
            }
        }

        item {
            OutlinedTextField(
                value = search,
                onValueChange = { search = it },
                label = { Text("Search code or species") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )
        }

        item {
            Row(
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                listOf(
                    "all" to "All",
                    "individual" to "Individuals",
                    "batch" to "Groups"
                ).forEach { (key,label) ->
                    FilterChip(
                        selected = filter == key,
                        onClick = { filter = key },
                        label = { Text(label) }
                    )
                }
            }
        }

        if (visible.isEmpty()) {
            item {
                Text(
                    if (animals.isEmpty())
                        "No livestock registered yet."
                    else "No matching livestock."
                )
            }
        }

        items(visible,key = { it.id }) { animal ->
            Card(
                modifier = Modifier.fillMaxWidth(),
                onClick = { selected = animal.id }
            ) {
                Column(
                    Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Text(
                        animal.code,
                        style = MaterialTheme.typography.titleMedium
                    )

                    Text(
                        "${displayName(animal.species)} | " +
                            displayName(animal.type)
                    )

                    Text("Population: ${animal.remaining}")

                    Text(
                        "Record movement or view history",
                        color = MaterialTheme.colorScheme.primary,
                        style = MaterialTheme.typography.bodySmall
                    )
                }
            }
        }
    }

    if (registering) {
        RegistrationDialog(
            saving = saving,
            error = error,
            onDismiss = {
                if (!saving) {
                    registering = false
                    error = null
                }
            },
            onSave = { code,species,type,sex,quantity ->
                saving = true
                error = null

                scope.launch {
                    try {
                        withContext(Dispatchers.IO) {
                            LivestockDatabase(context).use {
                                it.register(
                                    code,species,type,sex,quantity
                                )
                            }
                        }

                        registering = false

                        try {
                            refresh()
                        } catch (e: CancellationException) {
                            throw e
                        } catch (e: Exception) {
                            loadFailed = true
                            error = "Record saved. Refresh the registry."
                        }
                    } catch (e: CancellationException) {
                        throw e
                    } catch (e: SQLiteConstraintException) {
                        error = "Duplicate code or invalid livestock record."
                    } catch (e: IllegalArgumentException) {
                        error = e.message ?: "Invalid registration."
                    } catch (e: Exception) {
                        error = "Unable to save livestock."
                    } finally {
                        saving = false
                    }
                }
            }
        )
    }

    animals.firstOrNull { it.id == selected }?.let { animal ->
        LivestockMovementDialog(
            animal = animal,
            onDismiss = {
                selected = null
            },
            onSaved = {
                selected = null
                loading = true
                refreshKey++
            }
        )
    }
}

@Composable
private fun RegistrationDialog(
    saving: Boolean,
    error: String?,
    onDismiss: () -> Unit,
    onSave: (String,String,String,String,Int) -> Unit
) {
    var code by rememberSaveable { mutableStateOf("") }
    var species by rememberSaveable { mutableStateOf("pig") }

    var sex by rememberSaveable { mutableStateOf("unknown") }
    var quantity by rememberSaveable { mutableStateOf("1") }

    val population = quantity.toIntOrNull() ?: 0
    val type = if (population > 1) "batch" else "individual"
    val effectiveSex =
        if (type == "individual" && sex == "mixed") "unknown"
        else sex

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Register livestock") },
        text = {
            Column(
                Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                OutlinedTextField(
                    value = code,
                    onValueChange = { code = it.take(50) },
                    label = { Text("Unique livestock code") },
                    enabled = !saving,
                    singleLine = true
                )

                Text(
                    "Enter the total number of animals to register."
                )

                RegistryChoice(
                    "Species",
                    species,
                    LivestockDatabase.SPECIES,
                    !saving
                ) { species = it }

                RegistryChoice(
                    "Sex",
                    effectiveSex,
                    if (type == "batch")
                        listOf("unknown","male","female","mixed")
                    else
                        listOf("unknown","male","female"),
                    !saving
                ) { sex = it }

                OutlinedTextField(
                        value = quantity,
                        onValueChange = {
                            quantity = it.filter(Char::isDigit).take(7)
                        },
                        label = { Text("Quantity of livestock") },
                        keyboardOptions = KeyboardOptions(
                            keyboardType = KeyboardType.Number
                        ),
                        enabled = !saving,
                        singleLine = true
                    )

                error?.let {
                    Text(it,color = MaterialTheme.colorScheme.error)
                }
            }
        },
        confirmButton = {
            Button(
                enabled = !saving &&
                    code.isNotBlank() &&
                    population in 1..1000000,
                onClick = {
                    onSave(code,species,type,effectiveSex,population)
                }
            ) {
                Text(if (saving) "Saving..." else "Save livestock")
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
private fun RegistryChoice(
    label: String,
    selected: String,
    options: List<String>,
    enabled: Boolean,
    onSelect: (String) -> Unit
) {
    var expanded by remember { mutableStateOf(false) }

    Column {
        Text(label)

        Box {
            OutlinedButton(
                modifier = Modifier.fillMaxWidth(),
                enabled = enabled,
                onClick = { expanded = true }
            ) {
                Text(displayName(selected))
            }

            DropdownMenu(
                expanded = expanded,
                onDismissRequest = { expanded = false }
            ) {
                options.forEach { option ->
                    DropdownMenuItem(
                        text = { Text(displayName(option)) },
                        onClick = {
                            onSelect(option)
                            expanded = false
                        }
                    )
                }
            }
        }
    }
}
