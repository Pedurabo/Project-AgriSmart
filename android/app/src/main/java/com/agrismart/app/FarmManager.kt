package com.agrismart.app

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

internal data class ManagedFarm(
    val id: String,
    val name: String,
    val active: Boolean,
    val records: Long,
    val population: Long
)

@Composable
internal fun FarmManagementButton(
    enabled: Boolean = true,
    onChanged: () -> Unit
) {
    val context = LocalContext.current.applicationContext
    val scope = rememberCoroutineScope()

    var open by rememberSaveable { mutableStateOf(false) }
    var editing by rememberSaveable { mutableStateOf(false) }
    var name by rememberSaveable { mutableStateOf("") }

    var editId by rememberSaveable {
        mutableStateOf<String?>(null)
    }

    var farms by remember {
        mutableStateOf(emptyList<ManagedFarm>())
    }

    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var reload by remember { mutableIntStateOf(0) }

    fun execute(action: (LivestockDatabase) -> Unit) {
        if (busy) return

        busy = true
        error = null

        scope.launch {
            try {
                withContext(Dispatchers.IO) {
                    LivestockDatabase(context).use { db ->
                        action(db)
                    }
                }

                editing = false
                open = false
                onChanged()
            } catch (e: CancellationException) {
                throw e
            } catch (e: IllegalArgumentException) {
                error = e.message ?: "Invalid farm."
            } catch (e: Exception) {
                error = "Unable to save farm changes."
            } finally {
                busy = false
            }
        }
    }

    LaunchedEffect(open, reload) {
        if (open) {
            busy = true
            error = null

            try {
                farms = withContext(Dispatchers.IO) {
                    LivestockDatabase(context).use {
                        it.availableFarms()
                    }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                error = "Unable to load farms."
            } finally {
                busy = false
            }
        }
    }

    OutlinedButton(
        modifier = Modifier.fillMaxWidth(),
        enabled = enabled,
        onClick = {
            editing = false
            error = null
            open = true
        }
    ) {
        Text("Manage farms")
    }

    if (open) {
        AlertDialog(
            onDismissRequest = {
                if (!busy) {
                    if (editing) editing = false
                    else open = false
                }
            },
            title = {
                Text(
                    when {
                        !editing -> "Manage farms"
                        editId == null -> "Create new farm"
                        else -> "Rename farm"
                    }
                )
            },
            text = {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    if (busy) {
                        LinearProgressIndicator(
                            modifier = Modifier.fillMaxWidth()
                        )
                    }

                    if (editing) {
                        OutlinedTextField(
                            value = name,
                            onValueChange = {
                                name = it.take(100)
                                error = null
                            },
                            label = { Text("Farm name") },
                            singleLine = true,
                            enabled = !busy,
                            modifier = Modifier.fillMaxWidth()
                        )

                        if (editId == null) {
                            Text(
                                "The new farm will become active. " +
                                    "Your existing farms will be preserved."
                            )
                        }
                    } else {
                        Text(
                            "Each farm has its own livestock and financial records."
                        )

                        Button(
                            modifier = Modifier.fillMaxWidth(),
                            enabled = !busy,
                            onClick = {
                                name = ""
                                editId = null
                                editing = true
                                error = null
                            }
                        ) {
                            Text("Create new farm")
                        }

                        farms.forEach { farm ->
                            Surface(
                                modifier = Modifier.fillMaxWidth(),
                                shape = MaterialTheme.shapes.large,
                                color = if (farm.active) {
                                    MaterialTheme.colorScheme.primaryContainer
                                } else {
                                    MaterialTheme.colorScheme.surfaceVariant
                                }
                            ) {
                                Column(
                                    modifier = Modifier.padding(14.dp),
                                    verticalArrangement =
                                        Arrangement.spacedBy(8.dp)
                                ) {
                                    Text(
                                        farm.name,
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.Bold
                                    )

                                    if (farm.active) {
                                        Text(
                                            "Active farm",
                                            fontWeight = FontWeight.Bold
                                        )
                                    }

                                    Text("Livestock: ${farm.population}")
                                    Text("Records: ${farm.records}")

                                    if (!farm.active) {
                                        Button(
                                            modifier = Modifier.fillMaxWidth(),
                                            enabled = !busy,
                                            onClick = {
                                                execute {
                                                    it.switchFarm(farm.id)
                                                }
                                            }
                                        ) {
                                            Text("Switch farm")
                                        }
                                    }

                                    OutlinedButton(
                                        modifier = Modifier.fillMaxWidth(),
                                        enabled = !busy,
                                        onClick = {
                                            name = farm.name
                                            editId = farm.id
                                            editing = true
                                            error = null
                                        }
                                    ) {
                                        Text("Rename farm")
                                    }
                                }
                            }
                        }
                    }

                    error?.let {
                        Text(
                            it,
                            color = MaterialTheme.colorScheme.error
                        )

                        if (!editing) {
                            TextButton(
                                enabled = !busy,
                                onClick = { reload++ }
                            ) {
                                Text("Retry")
                            }
                        }
                    }
                }
            },
            confirmButton = {
                if (editing) {
                    Button(
                        enabled = !busy && name.isNotBlank(),
                        onClick = {
                            val id = editId
                            val value = name.trim()

                            execute { db ->
                                if (id == null) {
                                    db.createFarm(value)
                                } else {
                                    db.renameFarm(id, value)
                                }
                            }
                        }
                    ) {
                        Text(
                            if (editId == null) "Create farm"
                            else "Save changes"
                        )
                    }
                }
            },
            dismissButton = {
                TextButton(
                    enabled = !busy,
                    onClick = {
                        error = null

                        if (editing) {
                            editing = false
                        } else {
                            open = false
                        }
                    }
                ) {
                    Text(if (editing) "Cancel" else "Close")
                }
            }
        )
    }
}
