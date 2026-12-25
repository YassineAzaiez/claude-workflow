# Architecture — Clean Architecture for KMP

## The Three Layers

### 1. Domain Layer (Core)

The **innermost layer**. Contains business logic and contracts.

**Rules:**
- ZERO framework dependencies (no Android, no Compose, no Ktor, no Room)
- Only pure Kotlin + Coroutines/Flow
- Other layers depend on this — it depends on nothing

**Contents:**
- **Models**: Pure `data class` objects representing business entities
- **Repository interfaces**: Contracts that the data layer must implement
- **Use Cases** (optional): Encapsulate reusable business logic shared across ViewModels

**No empty packages:** the trees show where code goes *when it exists*. Create a package only when you have a file to put in it.

**Model organisation:**
- One file per type: when a `data class` contains other data classes, never declare them together in one file
- Group related models in a package named after the concept they belong to (`models/match/`)
- Put enums in an `enums/` package directly under `domain/`, not inside `models/`

```
domain/
├── models/
│   └── match/
│       ├── Match.kt
│       ├── Team.kt
│       └── Score.kt
├── enums/
│   └── MatchStatus.kt
├── repositories/
│   └── MatchRepository.kt
└── usecases/
    └── GetLiveMatchesUseCase.kt
```

```kotlin
// domain/models/match/Match.kt
data class Match(
    val id: String,
    val homeTeam: Team,
    val awayTeam: Team,
    val score: Score,
    val status: MatchStatus,
    val startTime: Instant,
)
```

```kotlin
// domain/models/match/Team.kt
data class Team(val name: String, val logoUrl: String)
```

```kotlin
// domain/models/match/Score.kt
data class Score(val home: Int, val away: Int)
```

```kotlin
// domain/enums/MatchStatus.kt
enum class MatchStatus { SCHEDULED, LIVE, FINISHED, POSTPONED }
```

```kotlin
// domain/repositories/MatchRepository.kt
interface MatchRepository {
    fun getLiveMatches(): Flow<List<Match>>
    suspend fun getMatchById(id: String): Match
    suspend fun getMatchesForDate(date: LocalDate): List<Match>
}
```

```kotlin
// domain/usecases/GetLiveMatchesUseCase.kt
// Use only when logic is shared across multiple ViewModels
class GetLiveMatchesUseCase(
    private val matchRepository: MatchRepository,
) {
    operator fun invoke(): Flow<List<Match>> =
        matchRepository.getLiveMatches()
            .map { matches -> matches.sortedBy { it.startTime } }
}
```

### 2. Data Layer (Infrastructure)

Implements domain contracts. Handles networking, persistence, caching.

**Rules:**
- Depends on Domain layer only
- DTOs are internal — never exposed to UI
- Mappers are extension functions converting DTO/Entity → Domain (and Domain → DTO/Entity only when needed)
- Repository implementations are the **only** public API

**Structure:**
```
data/
├── remote/
│   ├── MatchRemoteDataSource.kt      # Interface
│   ├── MatchRemoteDataSourceImpl.kt  # Ktor HTTP calls
│   ├── dto/
│   │   └── MatchDto.kt            # @Serializable — matches API JSON
│   └── mapper/
│       └── MatchMapper.kt         # Extension functions on DTOs
├── local/
│   ├── dao/
│   │   └── MatchDao.kt            # Room DAO or SQLDelight queries
│   └── entity/
│       └── MatchEntity.kt         # DB schema representation
├── repository/
│   └── MatchRepositoryImpl.kt     # Implements domain interface
└── MockData.kt                    # Preview/development data
```

**Remote data source rules:**
- Never name it `ApiService`. Name it after its responsibility, feature module, or partner: `MatchRemoteDataSource`, `AuthRemoteDataSource`, `StripePaymentRemoteDataSource`
- Never a plain class: always an `interface` plus an `Impl` class

```kotlin
// data/remote/MatchRemoteDataSource.kt
interface MatchRemoteDataSource {
    suspend fun getLiveFixtures(): List<MatchDto>
    suspend fun getFixture(id: String): MatchDto
    suspend fun getFixturesByDate(date: String): List<MatchDto>
}

// data/remote/MatchRemoteDataSourceImpl.kt
class MatchRemoteDataSourceImpl(
    private val client: HttpClient,
) : MatchRemoteDataSource {

    override suspend fun getLiveFixtures(): List<MatchDto> =
        client.get("api/fixtures/live").body<ApiResponse>().data

    override suspend fun getFixture(id: String): MatchDto =
        client.get("api/fixtures/$id").body()

    override suspend fun getFixturesByDate(date: String): List<MatchDto> =
        client.get("api/fixtures") {
            parameter("date", date)
        }.body<ApiResponse>().data
}
```

**Mapper pattern** — just extension functions on the DTO:
```kotlin
// data/remote/mapper/MatchMapper.kt
fun MatchDto.toDomain(): Match = Match(
    id = fixture.id.toString(),
    homeTeam = Team(name = teams.home.name, logoUrl = teams.home.logo ?: ""),
    awayTeam = Team(name = teams.away.name, logoUrl = teams.away.logo ?: ""),
    score = Score(home = goals.home ?: 0, away = goals.away ?: 0),
    status = fixture.status.short.toMatchStatus(),
    startTime = Instant.fromEpochSeconds(fixture.timestamp),
)

private fun String.toMatchStatus(): MatchStatus = when (this) {
    "1H", "2H", "HT", "ET", "P", "LIVE" -> MatchStatus.LIVE
    "FT", "AET", "PEN" -> MatchStatus.FINISHED
    "PST", "CANC" -> MatchStatus.POSTPONED
    else -> MatchStatus.SCHEDULED
}
```

If a domain model must be sent to the backend, add `fun Match.toDto()` in the same file. It stays in `data/`, so `domain/` never imports a DTO.

**Repository implementation:**
```kotlin
class MatchRepositoryImpl(
    private val remote: MatchRemoteDataSource,
) : MatchRepository {

    override fun getLiveMatches(): Flow<List<Match>> = flow {
        val dtos = remote.getLiveFixtures()
        emit(dtos.map { it.toDomain() })
    }

    override suspend fun getMatchById(id: String): Match {
        return remote.getFixture(id).toDomain()
    }

    override suspend fun getMatchesForDate(date: LocalDate): List<Match> {
        val dtos = remote.getFixturesByDate(date.toString())
        return dtos.map { it.toDomain() }
    }
}
```

### 3. UI Layer (Presentation)

Displays data and handles user interactions.

Follow the **kmp-compose-architecture** skill ([SKILL.md](../../kmp-compose-architecture/SKILL.md), section "State, action, event") for `UiState` / `UiAction` / `UiEvent`, the ViewModel, and the Screen. Top-level screens are split into `Root` and `Screen`.

**Rules:**
- Depends on Domain layer only (never imports `data.*`)
- ViewModels inject domain interfaces (not implementations)

**Structure:**
```
ui/
└── <screen>/
    ├── XScreen.kt
    ├── XViewModel.kt
    ├── components/   # Screen-specific composables
    └── uiState/      # XUiState, XUiAction, XUiEvent
```

**Data flow:**
```
User action → Screen → ViewModel.onAction()
                              ↓
                    Repository (domain interface)
                              ↓
                    RepositoryImpl (data layer)
                              ↓
                    Remote / Local data sources
                              ↓
                    Domain model returned
                              ↓
                    ViewModel updates UiState / emits UiEvent
                              ↓
                    Screen recomposes with new state
```

## Offline-First Pattern (Advanced)

When local DB is the source of truth:

```kotlin
class OfflineFirstMatchRepository(
    private val localDao: MatchDao,
    private val remote: MatchRemoteDataSource,
) : MatchRepository {

    override fun getLiveMatches(): Flow<List<Match>> =
        localDao.observeAll()                          // 1. Emit from DB
            .map { entities -> entities.map { it.toDomain() } }
            .onStart { syncFromRemote() }              // 2. Trigger remote sync

    private suspend fun syncFromRemote() {
        try {
            val dtos = remote.getLiveFixtures()
            localDao.upsertAll(dtos.map { it.toEntity() })
        } catch (_: Exception) { /* Silent fail — DB has stale data */ }
    }
}
```

## expect/actual Guidelines

Use `expect`/`actual` ONLY for:
- Platform-specific APIs (e.g., `Context` on Android, `NSUserDefaults` on iOS)
- Platform-specific libraries with no KMP alternative
- File system access, Bluetooth, sensors

**NEVER** use for:
- Business logic
- Data transformations
- UI components (use Compose Multiplatform)
- Networking (use Ktor)
- Serialization (use kotlinx.serialization)

## DataSource Pattern

When a repository combines remote and local data, give each side its own data source (interface + impl). The remote one is shown in the Data Layer section above.

```kotlin
// data/local/MatchLocalDataSource.kt
interface MatchLocalDataSource {
    fun observeAll(): Flow<List<MatchEntity>>
    suspend fun upsert(entities: List<MatchEntity>)
    suspend fun getByDate(date: String): List<MatchEntity>
}

// data/local/MatchLocalDataSourceImpl.kt
class MatchLocalDataSourceImpl(private val dao: MatchDao) : MatchLocalDataSource {
    override fun observeAll(): Flow<List<MatchEntity>> = dao.observeAll()
    override suspend fun upsert(entities: List<MatchEntity>) = dao.upsert(entities)
    override suspend fun getByDate(date: String): List<MatchEntity> = dao.getByDate(date)
}

// data/repository/MatchRepositoryImpl.kt — coordinates data sources
class MatchRepositoryImpl(
    private val remote: MatchRemoteDataSource,
    private val local: MatchLocalDataSource,
) : MatchRepository {
    override suspend fun getMatchesForDate(date: LocalDate): List<Match> {
        val dtos = remote.getFixturesByDate(date.toString())
        local.upsert(dtos.map { it.toEntity() })
        return local.getByDate(date.toString()).map { it.toDomain() }
    }
}
```

## Room DAO (Android)

```kotlin
@Entity(tableName = "matches")
data class MatchEntity(
    @PrimaryKey val id: String,
    val homeTeamName: String,
    val awayTeamName: String,
    val homeScore: Int,
    val awayScore: Int,
    val status: String,
    val date: String,
    val leagueName: String,
)

@Dao
interface MatchDao {
    @Query("SELECT * FROM matches WHERE date = :date")
    suspend fun getByDate(date: String): List<MatchEntity>

    @Upsert
    suspend fun upsert(matches: List<MatchEntity>)

    @Query("SELECT * FROM matches")
    fun observeAll(): Flow<List<MatchEntity>>

    @Query("DELETE FROM matches WHERE date < :date")
    suspend fun deleteOlderThan(date: String)
}
```

## SQLDelight (KMP)

```sql
-- Match.sq
CREATE TABLE MatchEntity (
    id TEXT NOT NULL PRIMARY KEY,
    home_team_name TEXT NOT NULL,
    away_team_name TEXT NOT NULL,
    home_score INTEGER NOT NULL DEFAULT 0,
    away_score INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    date TEXT NOT NULL,
    league_name TEXT NOT NULL
);

getByDate:
SELECT * FROM MatchEntity WHERE date = ?;

upsert:
INSERT OR REPLACE INTO MatchEntity
(id, home_team_name, away_team_name, home_score, away_score, status, date, league_name)
VALUES (?, ?, ?, ?, ?, ?, ?, ?);

observeAll:
SELECT * FROM MatchEntity;

deleteOlderThan:
DELETE FROM MatchEntity WHERE date < ?;
```

## Convention Plugins (build-logic/)

For multi-module KMP projects, centralize build config:

```
build-logic/
├── convention/
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       ├── KmpLibraryConventionPlugin.kt
│       ├── AndroidComposeConventionPlugin.kt
│       └── AndroidFeatureConventionPlugin.kt
└── settings.gradle.kts
```

```kotlin
// build-logic/convention/src/main/kotlin/KmpLibraryConventionPlugin.kt
class KmpLibraryConventionPlugin : Plugin<Project> {
    override fun apply(target: Project) = with(target) {
        with(pluginManager) {
            apply("org.jetbrains.kotlin.multiplatform")
        }
        extensions.configure<KotlinMultiplatformExtension> {
            androidTarget()
            iosX64(); iosArm64(); iosSimulatorArm64()
            sourceSets {
                commonMain.dependencies { /* shared deps */ }
                commonTest.dependencies { implementation(kotlin("test")) }
            }
        }
    }
}

// Apply in modules:
// domain/build.gradle.kts
plugins { id("kmp-library") }
// No other config needed — convention plugin handles everything
```
