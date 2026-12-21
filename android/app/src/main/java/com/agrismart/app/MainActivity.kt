package com.agrismart.app

import android.os.Bundle
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withContext
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

private val Forest = Color(0xFF174C37)
private val Leaf = Color(0xFF367A54)
private val Canvas = Color(0xFFF5F7F3)
private val Ink = Color(0xFF182820)
private val Muted = Color(0xFF58665D)
private val PaleGreen = Color(0xFFDCEBDF)

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        enableEdgeToEdge()

        setContent {
            MaterialTheme(
                colorScheme = lightColorScheme(
                    primary = Forest,
                    secondary = Leaf,
                    background = Canvas,
                    surface = Color.White,
                    onSurface = Ink,
                    onBackground = Ink
                )
            ) {
                AgriSmartApp()
            }
        }
    }
}

private enum class Destination(
    val label: String,
    val icon: ImageVector
) {
    HOME("Home", Icons.Default.Home),
    LIVESTOCK("Livestock", Icons.Default.Pets),
    FEED("Feed", Icons.Default.Grass),
    HEALTH("Health", Icons.Default.MedicalServices),
    MORE("More", Icons.Default.Menu)
}

private data class FarmModule(
    val name: String,
    val description: String,
    val icon: ImageVector
)

private fun modulesFor(
    destination: Destination
): List<FarmModule> {

    return when (destination) {

        Destination.HOME -> listOf(
            FarmModule(
                "Animal registry",
                "View and manage livestock",
                Icons.Default.Pets
            ),
            FarmModule(
                "Farm activities",
                "Daily operational records",
                Icons.Default.List
            ),
            FarmModule(
                "Preventive care",
                "Upcoming health activities",
                Icons.Default.Event
            )
        )

        Destination.LIVESTOCK -> listOf(
            FarmModule(
                "Animal registry",
                "Individual animals and groups",
                Icons.Default.Pets
            ),
            FarmModule(
                "Population",
                "Stock movements and balances",
                Icons.Default.Groups
            ),
            FarmModule(
                "Breeding",
                "Reproduction and offspring",
                Icons.Default.Favorite
            ),
            FarmModule(
                "Growth",
                "Weight and performance",
                Icons.Default.TrendingUp
            ),
            FarmModule(
                "Housing",
                "Animal housing and locations",
                Icons.Default.Home
            )
        )

        Destination.FEED -> listOf(
            FarmModule(
                "Feed inventory",
                "Stock, suppliers and purchases",
                Icons.Default.Inventory2
            ),
            FarmModule(
                "Feed consumption",
                "Daily feeding records",
                Icons.Default.Grass
            ),
            FarmModule(
                "Feed formulation",
                "Recipes and feed production",
                Icons.Default.Science
            ),
            FarmModule(
                "Feed analytics",
                "Consumption and cost trends",
                Icons.Default.TrendingUp
            )
        )

        Destination.HEALTH -> listOf(
            FarmModule(
                "Health records",
                "Animal health observations",
                Icons.Default.Favorite
            ),
            FarmModule(
                "Veterinary visits",
                "Professional veterinary care",
                Icons.Default.MedicalServices
            ),
            FarmModule(
                "Medicine inventory",
                "Medicines, stock and expiry",
                Icons.Default.Medication
            ),
            FarmModule(
                "Treatments",
                "Treatment and administration records",
                Icons.Default.Healing
            ),
            FarmModule(
                "Preventive care",
                "Vaccinations and reminders",
                Icons.Default.Event
            )
        )

        Destination.MORE -> listOf(
            FarmModule(
                "Finances",
                "Accounts and financial records",
                Icons.Default.AccountBalanceWallet
            ),
            FarmModule(
                "Reports",
                "Farm performance and summaries",
                Icons.Default.Assessment
            ),
            FarmModule(
                "Farm activities",
                "Daily operational records",
                Icons.Default.List
            ),
            FarmModule(
                "Farm settings",
                "Farm and application preferences",
                Icons.Default.Settings
            ),
            FarmModule(
                "About AgriSmart",
                "Application information",
                Icons.Default.Info
            )
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun AgriSmartApp() {

    var selected by rememberSaveable {
        mutableStateOf(Destination.HOME)
    }

    var module by rememberSaveable {
        mutableStateOf<String?>(null)
    }

    BackHandler(
        enabled = module != null ||
            selected != Destination.HOME
    ) {
        if (module != null) {
            module = null
        } else {
            selected = Destination.HOME
        }
    }

    Scaffold(
        containerColor = Canvas,

        topBar = {
            TopAppBar(
                title = {
                    Text(
                        module ?: "AgriSmart",
                        fontWeight = FontWeight.Bold,
                        color = Forest
                    )
                },

                navigationIcon = {
                    if (module != null) {
                        IconButton(
                            onClick = { module = null }
                        ) {
                            Icon(
                                Icons.Default.ArrowBack,
                                contentDescription = "Back"
                            )
                        }
                    }
                },

                actions = {
                    IconButton(
                        onClick = {
                            module = "Farm settings"
                        }
                    ) {
                        Icon(
                            Icons.Default.Settings,
                            contentDescription = "Settings",
                            tint = Forest
                        )
                    }
                },

                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = Canvas
                )
            )
        },

        bottomBar = {
            NavigationBar(
                containerColor = Color.White
            ) {
                Destination.entries.forEach { destination ->

                    NavigationBarItem(
                        selected = selected == destination,

                        onClick = {
                            selected = destination
                            module = null
                        },

                        icon = {
                            Icon(
                                destination.icon,
                                contentDescription = destination.label
                            )
                        },

                        label = {
                            Text(destination.label)
                        },

                        colors = NavigationBarItemDefaults.colors(
                            selectedIconColor = Forest,
                            selectedTextColor = Forest,
                            indicatorColor = PaleGreen,
                            unselectedIconColor = Muted,
                            unselectedTextColor = Muted
                        )
                    )
                }
            }
        }

    ) { padding ->

        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
        ) {

            val openedModule = module

            when {

                openedModule != null -> {
                    ModuleScreen(
                        name = openedModule,
                        goBack = { module = null }
                    )
                }

                selected == Destination.HOME -> {
                    Dashboard(
                        navigate = {
                            selected = it
                            module = null
                        },
                        openModule = { module = it }
                    )
                }

                else -> {
                    ModuleList(
                        destination = selected,
                        openModule = { module = it }
                    )
                }
            }
        }
    }
}

@Composable
private fun Dashboard(
    navigate: (Destination) -> Unit,
    openModule: (String) -> Unit
) {
    val context = LocalContext.current.applicationContext

    var summary by remember {
        mutableStateOf<FarmSummary?>(null)
    }

    var farmRefresh by remember {
        mutableStateOf(0)
    }

    LaunchedEffect(farmRefresh) {
        try {
            summary = withContext(Dispatchers.IO) {
                LivestockDatabase(context).use { it.summary() }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            summary = null
        }
    }

    LazyColumn(
        contentPadding = PaddingValues(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {

        item {
            Column(
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Text(
                    "Farm overview",
                    style = MaterialTheme.typography.headlineMedium,
                    fontWeight = FontWeight.Bold
                )

                Text(
                    "Manage your farm in one place.",
                    color = Muted
                )

                FarmManagementButton(
                    onChanged = {
                        summary = null
                        farmRefresh++
                    }
                )
            }
        }

        item {
            Card(
                colors = CardDefaults.cardColors(
                    containerColor = Forest
                ),
                shape = RoundedCornerShape(24.dp)
            ) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(24.dp),

                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {

                    Icon(
                        Icons.Default.Grass,
                        contentDescription = null,
                        tint = PaleGreen,
                        modifier = Modifier.size(36.dp)
                    )

                    Text(
                        summary?.name ?: "Your farm workspace",
                        color = Color.White,
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold
                    )

                    Text(
                        if (summary?.name != null) "Manage your local farm records." else "Create a farm through Animal registry.",
                        color = PaleGreen
                    )

                    Surface(
                        color = Color(0xFF286449),
                        shape = RoundedCornerShape(8.dp)
                    ) {
                        Text(
                            if (summary?.name != null) "Local workspace" else "Not connected",
                            modifier = Modifier.padding(
                                horizontal = 12.dp,
                                vertical = 8.dp
                            ),
                            color = Color.White
                        )
                    }
                }
            }
        }

        item {
            Row(
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                MetricCard(
                    label = "Livestock",
                    icon = Icons.Default.Pets,
                    value = summary?.takeIf {
                        it.name != null
                    }?.total?.toString() ?: "\u2014",
                    status = if (summary?.name != null)
                        "Local records" else "Unavailable",
                    modifier = Modifier.weight(1f),
                    onClick = {
                        navigate(Destination.LIVESTOCK)
                    }
                )

                MetricCard(
                    label = "Feed stock",
                    icon = Icons.Default.Grass,
                    modifier = Modifier.weight(1f),
                    onClick = {
                        navigate(Destination.FEED)
                    }
                )
            }
        }

        item {
            Row(
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                MetricCard(
                    label = "Health alerts",
                    icon = Icons.Default.MedicalServices,
                    modifier = Modifier.weight(1f),
                    onClick = {
                        navigate(Destination.HEALTH)
                    }
                )

                MetricCard(
                    label = "Finances",
                    icon = Icons.Default.AccountBalanceWallet,
                    modifier = Modifier.weight(1f),
                    onClick = {
                        openModule("Finances")
                    }
                )
            }
        }

        item {
            Text(
                "Quick access",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.SemiBold
            )
        }

        items(
            modulesFor(Destination.HOME)
        ) { item ->

            ModuleCard(
                item = item,
                onClick = {
                    openModule(item.name)
                }
            )
        }
    }
}

@Composable
private fun MetricCard(
    label: String,
    icon: ImageVector,
    modifier: Modifier,
    value: String = "\u2014",
    status: String = "Unavailable",
    onClick: () -> Unit
) {

    Card(
        modifier = modifier,
        onClick = onClick,
        colors = CardDefaults.cardColors(
            containerColor = Color.White
        ),
        shape = RoundedCornerShape(18.dp)
    ) {

        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(18.dp),

            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {

            Icon(
                icon,
                contentDescription = null,
                tint = Leaf,
                modifier = Modifier.size(26.dp)
            )

            Text(
                value,
                style = MaterialTheme.typography.headlineMedium,
                fontWeight = FontWeight.Bold
            )

            Text(
                label,
                style = MaterialTheme.typography.bodyMedium
            )

            Text(
                status,
                color = Muted,
                style = MaterialTheme.typography.labelSmall
            )
        }
    }
}

@Composable
private fun ModuleList(
    destination: Destination,
    openModule: (String) -> Unit
) {

    val title = when (destination) {
        Destination.LIVESTOCK -> "Livestock management"
        Destination.FEED -> "Feed management"
        Destination.HEALTH -> "Animal health"
        Destination.MORE -> "Farm management"
        Destination.HOME -> "Farm overview"
    }

    LazyColumn(
        contentPadding = PaddingValues(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {

        item {
            Text(
                title,
                style = MaterialTheme.typography.headlineMedium,
                fontWeight = FontWeight.Bold
            )
        }

        items(
            modulesFor(destination)
        ) { item ->

            ModuleCard(
                item = item,
                onClick = {
                    openModule(item.name)
                }
            )
        }
    }
}

@Composable
private fun ModuleCard(
    item: FarmModule,
    onClick: () -> Unit
) {

    Card(
        onClick = onClick,
        colors = CardDefaults.cardColors(
            containerColor = Color.White
        ),
        shape = RoundedCornerShape(16.dp)
    ) {

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(18.dp),

            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(16.dp)
        ) {

            Surface(
                color = PaleGreen,
                shape = RoundedCornerShape(12.dp)
            ) {
                Icon(
                    item.icon,
                    contentDescription = null,
                    tint = Forest,
                    modifier = Modifier.padding(12.dp)
                )
            }

            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {

                Text(
                    item.name,
                    fontWeight = FontWeight.SemiBold
                )

                Text(
                    item.description,
                    style = MaterialTheme.typography.bodySmall,
                    color = Muted
                )
            }

            Icon(
                Icons.Default.ChevronRight,
                contentDescription = "Open ${item.name}",
                tint = Muted
            )
        }
    }
}

@Composable
private fun ModuleScreen(
    name: String,
    goBack: () -> Unit
) {
    if (name == "Animal registry") {
        LivestockRegistryScreen()
        return
    }

    val description = when (name) {
        "About AgriSmart" ->
            "AgriSmart 0.4.0-dev2 - Multi-farm and financial management."

        "Farm settings" ->
            "Farm connection and authentication are not configured yet."

        else ->
            "This module is ready for its farm data integration."
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(28.dp),

        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {

        Surface(
            color = PaleGreen,
            shape = RoundedCornerShape(24.dp)
        ) {
            Icon(
                Icons.Default.Grass,
                contentDescription = null,
                modifier = Modifier
                    .padding(24.dp)
                    .size(48.dp),
                tint = Forest
            )
        }

        Spacer(Modifier.height(24.dp))

        Text(
            name,
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.Bold
        )

        Spacer(Modifier.height(12.dp))

        Text(
            description,
            color = Muted,
            style = MaterialTheme.typography.bodyMedium
        )

        Spacer(Modifier.height(24.dp))

        OutlinedButton(
            onClick = goBack
        ) {
            Icon(
                Icons.Default.ArrowBack,
                contentDescription = null
            )

            Spacer(Modifier.width(8.dp))

            Text("Go back")
        }
    }
}
