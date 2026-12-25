---
name: kmp-navigation
description: |
  Best-practice Navigation 3 for Android and Kotlin Multiplatform (Android + iOS) - per-feature api/impl modules, NavKey routes, app-owned back stacks, Navigator, entry providers, NavDisplay, serialization, tabs, auth flow and ViewModel arguments. Use this skill whenever adding a route or screen, creating a feature's navigation, navigating between features, handling back, changing bottom bar tabs, adding transitions, or reviewing navigation code. Trigger on phrases like "add a route", "add a screen", "navigate between screens", "back stack", "NavKey", "NavDisplay", "entryProvider", "Navigator", "api module", or "cross-feature navigation".
---

# KMP Navigation (Navigation 3)

The app owns its back stacks as state and `NavDisplay` renders them. There is no `NavController`, `NavHost` or nav graph; don't add Navigation 2 APIs or dependencies.

This is the target structure for new work. See **Applying it to an existing project** if the code is organised differently.

## Principles

- **State is the source of truth.** Navigating means changing a back stack.
- **One writer.** Only `Navigator` mutates back stacks.
- **Features expose keys, not implementations.** Other modules may depend on a feature's `api`, never its `impl`.
- **Screens don't know about navigation.** They receive lambdas, so they can be previewed and tested alone.
- **Keys carry IDs and small values**, never domain objects.
- **Every key on a stack is serializable and registered.**

## Module layout

```
:core:navigation          Navigator, NavigationState
:feature:<name>:api       route keys and their serializers module
:feature:<name>:impl      screens, ViewModels, entry providers, DI
:shared (app module)      back stacks, NavDisplay, combines all features
```

| Module | May depend on |
|---|---|
| `api` | Navigation 3 runtime, serialization |
| `impl` | its own `api`, other features' `api`, `core:*` |
| `core:navigation` | Navigation 3 runtime, never a feature |
| app module | every `api` and `impl` |

Create an `api` module only for a feature that has a key to expose.

## Keys (`api`)

```kotlin
// :feature:product:api
@Serializable
data class ProductDetailsKey(val productId: String) : NavKey

val productSerializersModule = SerializersModule {
    polymorphic(NavKey::class) {
        subclass(ProductDetailsKey::class, ProductDetailsKey.serializer())
    }
}
```

`data object` for no arguments, `data class` otherwise. Name keys `<Screen>Key`. Non-JVM targets such as iOS can't find serializers by reflection, so every key must be registered. A missing one fails at runtime, not at compile time.

## Entry providers (`impl`)

```kotlin
// :feature:home:impl
fun EntryProviderScope<NavKey>.homeEntries(navigator: Navigator) {
    entry<HomeKey> {
        HomeScreen(
            viewModel = koinViewModel(),
            onProductClick = { navigator.navigate(ProductDetailsKey(it)) },
        )
    }
}
```

- The entry block connects a screen's lambdas to the `Navigator`; the screen itself never sees it.
- `key` is already typed. Pass its values to the ViewModel with `koinViewModel(parameters = { parametersOf(key.productId) })`, importing Koin's `parametersOf`.
- Create ViewModels inside the `entry` block.
- ViewModels don't hold a `Navigator`. After async work they emit a one-time event, and the screen calls the lambda.

## Assembly (app module)

```kotlin
val navConfig = SavedStateConfiguration {
    serializersModule = SerializersModule {
        include(homeSerializersModule)
        include(productSerializersModule)
    }
}

val entries = entryProvider {
    homeEntries(navigator)
    productEntries(navigator)
}
```

Pass `navConfig` to every `rememberNavBackStack` and render with `NavDisplay(onBack = { navigator.goBack() })`. Add entry decorators for saveable state first, then the ViewModel store, so each entry keeps its own state and its ViewModel is cleared when popped.

## Tabs and back

- Give each top-level key its own back stack. Navigating to one switches tab; anything else is pushed on the current tab.
- Ignore a push equal to the top of the stack, so a double tap can't open a screen twice.
- Back pops the current stack; at a tab's root it returns to the start tab.
- iOS has no system back button, so every non-root screen needs a visible one.

## Auth flow

Drive it from observed auth state in the app module. Show nothing (or a splash) while unknown; reset the stacks when it changes. Screens don't navigate to or from sign-in themselves.

## Transitions and deep links

- Set transitions on `NavDisplay`; use entry `metadata` only for screens that differ.
- Turn a deep link URL into keys in the app module and push them through `Navigator`.
- `:androidApp` and `iosApp` hold no navigation logic beyond forwarding the URL.

## Applying it to an existing project

Many projects start with all routes in one sealed interface in the app module, which is reasonable for small apps. Migrate one feature at a time, building after each:

1. Move `Navigator` and `NavigationState` into `:core:navigation`.
2. Create the feature's `api` module and move its keys there.
3. Register them in `navConfig`.
4. Move its entry providers into the implementation module.
5. Replace any dependency on another feature's implementation with its `api`.

**NutriSport today:** routes are in `Screens`, and routes, `Navigator` and entry providers are all in `:shared` under `navigation/`. Features are single modules. Follow the existing layout for small changes until a feature is migrated.

## Checklist: adding a screen

- [ ] Add the key to the feature's `api` and register its serializer
- [ ] Give the screen a lambda for every place it can go
- [ ] Add the entry in `impl` and make sure the app module includes it
- [ ] Register the ViewModel in the feature's DI module (see **kmp-di-koin**)
- [ ] Check back behaviour and state restoration, on iOS too

## Packages

Never create empty packages inside a source set. Empty source set folders are fine. Create a package only together with its first file, and remove it when its last file is moved or deleted (`.claude/scripts/remove-empty-packages.sh`).
