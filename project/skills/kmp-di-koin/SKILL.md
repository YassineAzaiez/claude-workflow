---
name: kmp-di-koin
description: |
  Koin dependency injection setup for Kotlin Multiplatform (Android + iOS) - module definitions per layer, ViewModel injection, assembling modules in :shared, platform modules for Android/iOS, and koinViewModel() in composables. Use this skill whenever setting up Koin, defining a DI module, providing a repository or ViewModel, injecting a dependency, or starting Koin from the Android Application class and the iOS entry point. Trigger on phrases like "set up Koin", "add a Koin module", "inject a dependency", "DI module", "koinViewModel", "provide a ViewModel", "startKoin", or "single/viewModel/factory".
---

# KMP Dependency Injection (Koin)

## Principles

- One Koin module per feature layer — create it only if there are dependencies to provide.
- Feature modules are assembled in `:shared` (`allFeatureModules`), never in feature modules themselves.
- Modules are defined in `commonMain`. Dependencies that only exist per platform (Ktor engine, Room builder, DataStore path, anything needing `Context`) go into an `expect`/`actual` platform module.
- In Compose root composables, always inject ViewModels via `koinViewModel()`.

---

## Dependencies

| Source set | Artifact | Provides |
|---|---|---|
| `commonMain` | `io.insert-koin:koin-core` | `module`, `singleOf`, `factoryOf`, `bind`, `startKoin` |
| `commonMain` (presentation) | `io.insert-koin:koin-compose` | `koinInject()` |
| `commonMain` (presentation) | `io.insert-koin:koin-compose-viewmodel` | `viewModelOf`, `koinViewModel()` |
| `androidMain` | `io.insert-koin:koin-android` | `androidContext()`, `androidLogger()` |

Imports in common code — never the `org.koin.androidx.*` variants:

```kotlin
import org.koin.core.module.dsl.singleOf
import org.koin.core.module.dsl.factoryOf
import org.koin.core.module.dsl.bind
import org.koin.core.module.dsl.viewModelOf        // viewModelOf / viewModel { }
import org.koin.compose.viewmodel.koinViewModel    // koinViewModel()
```

---

## Module Definitions

Prefer the constructor-reference overloads (`singleOf`, `viewModelOf`, `factoryOf`) — they are more concise and let Koin resolve parameters automatically. Only fall back to the lambda overloads (`single { ... }`, `viewModel { ... }`, `factory { ... }`) when constructor injection alone is not enough, e.g. when you need to call a factory method, pass a named/qualified dependency, or do post-construction setup.

### Data layer module

```kotlin
// feature:notes:data
val notesDataModule = module {
    singleOf(::RoomNoteRepository) { bind<NoteRepository>() }
}
```

### Presentation layer module

```kotlin
// feature:notes:presentation
val notesPresentationModule = module {
    viewModelOf(::NoteListViewModel)
    viewModelOf(::NoteDetailViewModel)
}
```

### Core data module (example)

```kotlin
// core:data — commonMain
val coreDataModule = module {
    includes(platformModule)

    // singleOf works when the class has a single injectable constructor
    singleOf(::SessionPreferences)

    // Lambda overload needed here — calling a factory method, not a constructor
    single { HttpClientFactory.create(get()) }
}
```

### Platform module (`expect`/`actual`)

Anything that is constructed differently per platform is provided by a platform module that the common module includes:

```kotlin
// core:data — commonMain
expect val platformModule: Module

// core:data — androidMain
actual val platformModule = module {
    single<HttpClientEngine> { OkHttp.create() }
    single { createDataStore(androidContext()) }
}

// core:data — iosMain
actual val platformModule = module {
    single<HttpClientEngine> { Darwin.create() }
    single { createDataStore() }
}
```

Only create a platform module when a module actually has platform-specific dependencies.

---

## Assembly

`:shared` is the entry point that assembles the app:

| Module | File | Role |
|---|---|---|
| `:core:di` | `InitKoin.kt` | `startKoin(config, featureModules)` starts Koin with the feature modules plus `coreDataModule` |
| `:shared` | `di/AppModule.kt` | holds `allFeatureModules`; `startKoin(config)` passes it to `:core:di` |

Register a new feature module in `allFeatureModules`, and add the feature as a dependency in `shared/build.gradle.kts`:

```kotlin
// :shared — commonMain, package com.example.nutrisport.di
private val allFeatureModules = listOf(
    authModule,
    profileModule,
    // ...
    navigationModule,
)

fun startKoin(config: (KoinApplication.() -> Unit)? = null) {
    startKoin(
        config = config,
        featureModules = allFeatureModules,
    )
}
```

`navigationModule` (`di/NavigationModule.kt`) lives in `:shared` too, next to the app navigation graph.

### Android (`:androidApp`)

```kotlin
import com.example.nutrisport.di.startKoin

class MyApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        startKoin {
            androidContext(this@MyApplication)
        }
    }
}
```

### iOS (`:shared`, `iosMain/MainViewController.kt`)

```kotlin
import com.example.nutrisport.di.startKoin

fun MainViewController() = ComposeUIViewController({ startKoin(null) }) { App() }
```

Koin starts in the view controller's `configure` block. This is safe only while the view controller is created once: a second `startKoin` throws. Don't add another start call on iOS.

---

## Injecting in Composables

Always use `koinViewModel()` in Root composables:

```kotlin
@Composable
fun NoteListRoot(
    onNavigateToDetail: (String) -> Unit,
    viewModel: NoteListViewModel = koinViewModel()
) { ... }
```

Never pass ViewModels down the composable tree — inject at the Root level only.

`koinViewModel()` comes from `org.koin.compose.viewmodel` and works on both platforms. A `SavedStateHandle` constructor parameter is resolved automatically by `viewModelOf`.

---

## Scoping Rules

| Scope | Preferred form | Fallback form | When to use |
|---|---|---|---|
| Singleton | `singleOf(::Impl) { bind<Interface>() }` | `single { ... }` | One instance for the app lifetime (repositories, HttpClient, DB) |
| ViewModel | `viewModelOf(::MyViewModel)` | `viewModel { ... }` | ViewModel instances scoped to their lifecycle |
| Factory | `factoryOf(::Impl)` | `factory { ... }` | New instance on every injection (rare — prefer singleton or ViewModel) |

Use the `*Of` constructor-reference form by default. Only use the lambda form when you cannot express the binding with a constructor reference (factory methods, named qualifiers, manual setup).

---

## Naming Conventions

| Thing | Convention | Example |
|---|---|---|
| Koin module | `<feature><Layer>Module` | `notesDataModule`, `notesPresentationModule` |

---

## Worker DI

WorkManager is Android-only. Worker bindings (`worker { }` scope, `KoinWorkerFactory`) go into an `androidMain` platform module, never into a common module; the iOS counterpart (e.g. `BGTaskScheduler`) is wired in the `iosMain` platform module behind the same common interface. For the Android side, see the **android-background** skill.

---

## Checklist: Adding DI for a New Feature

- [ ] Define `val <feature>DataModule = module { ... }` in `feature:data`
- [ ] Define `val <feature>PresentationModule = module { ... }` in `feature:presentation`
- [ ] Add an `expect`/`actual` platform module if the feature has platform-specific dependencies — with actuals in `androidMain` **and** `iosMain`
- [ ] Register the modules in `allFeatureModules` in `:shared`
- [ ] Use `koinViewModel()` in all Root composables

## Packages

Never create empty packages inside a source set. Empty source set folders are fine. Create a package only together with its first file, and remove it when its last file is moved or deleted (`.claude/scripts/remove-empty-packages.sh`).
