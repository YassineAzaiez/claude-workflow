---
name: kmp-compose-architecture
description: |
  Screen-level architecture for Compose on Kotlin Multiplatform (Android + iOS) and Android - MVI with UiState, UiAction and UiEvent, ViewModel, Root/Screen split, one-time events, UiText, UI models, state ownership, process death, stability, recomposition, side effects, lazy layouts, animations and TextField. Use this skill whenever creating or reviewing a screen or ViewModel, defining state, actions or events, collecting events, adding side effects, handling process death, or tuning screen performance. For individual components see kmp-compose-components. Trigger on phrases like "add a ViewModel", "create a screen", "MVI", "UiState", "UiAction", "UiEvent", "ObserveAsEvents", "UiText", "SavedStateHandle", "recomposition", "@Stable", "LaunchedEffect", "LazyColumn performance", "derivedStateOf", or "state ownership".
---

# KMP Compose Screen Architecture

Screens are Compose Multiplatform code in `commonMain`, shared by Android and iOS. For Android-only projects the same rules apply.

## Core principle

The UI is dumb: composables render state and forward user actions. Logic and data transformation live in the ViewModel, domain or data layer.

## Dependencies

Imports stay `androidx.compose.*` and `androidx.lifecycle.*`. In `commonMain` use the JetBrains lifecycle artifacts (`org.jetbrains.androidx.lifecycle:*`) and `io.insert-koin:koin-compose-viewmodel`.

## State, action, event

| Type | Kind | Direction | Purpose |
|---|---|---|---|
| `<Screen>UiState` | `data class` with defaults | ViewModel → UI | Everything the screen renders |
| `<Screen>UiAction` | `sealed interface` | UI → ViewModel | User intents the ViewModel handles |
| `<Screen>UiEvent` | `sealed interface` | ViewModel → UI | One-time effects |

```
ui/
├── ProfileScreen.kt        # Root + Screen
├── ProfileViewModel.kt
├── components/             # only if the screen has its own components
└── uiState/
    ├── ProfileUiState.kt
    ├── ProfileUiAction.kt
    └── ProfileUiEvent.kt
```

Create only the types and packages the screen needs.

```kotlin
data class ProfileUiState(
    val name: String = "",
    val isCountryPickerOpen: Boolean = false,   // dialog visibility is state
    val isLoading: Boolean = false,
)

sealed interface ProfileUiAction {
    data class OnNameChange(val name: String) : ProfileUiAction
    data object OnUpdateClick : ProfileUiAction
}

sealed interface ProfileUiEvent {
    data object ProfileSaved : ProfileUiEvent
    data class ShowError(val message: UiText) : ProfileUiEvent
}
```

Independently loading sections each get their own state, e.g. `SectionState<T>(data, isLoading, error)`.

### When to use an event

Only for a one-time effect that **only the ViewModel can decide**: navigating after a successful save, a snackbar for a failed request, starting a platform action after business logic.

Not for:
- navigation straight from a click: call the screen's callback directly, without `onAction`;
- dialogs and sheets: keep their visibility in state;
- anything derivable from state, such as an inline error with a retry button.

## ViewModel

```kotlin
class ProfileViewModel(
    private val repository: ProfileRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(ProfileUiState())
    val uiState = _uiState.asStateFlow()

    private val _uiEvent = Channel<ProfileUiEvent>()
    val uiEvent = _uiEvent.receiveAsFlow()

    fun onAction(action: ProfileUiAction) {
        when (action) {
            is ProfileUiAction.OnNameChange -> _uiState.update { it.copy(name = action.name) }
            ProfileUiAction.OnUpdateClick -> updateProfile()
        }
    }

    private fun updateProfile() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }
            val result = repository.updateName(_uiState.value.name)
            _uiState.update { it.copy(isLoading = false) }

            when (result) {
                is Result.Success -> _uiEvent.send(ProfileUiEvent.ProfileSaved)
                is Result.Error -> _uiEvent.send(
                    ProfileUiEvent.ShowError(UiText.Resource(Res.string.update_failed))
                )
            }
        }
    }
}
```

- All user input enters through `onAction`.
- Change state with `_uiState.update { it.copy(...) }`.
- Use a `Channel` for events. A `SharedFlow` without replay drops events emitted while nothing collects.
- Handle both `Result` branches with `when` (see **kmp-data-layer**).
- Inject a dispatcher only when the class uses a non-main one **and** is unit-tested.

## Collecting events

```kotlin
@Composable
fun <T> ObserveAsEvents(events: Flow<T>, onEvent: suspend (T) -> Unit) {
    val lifecycleOwner = LocalLifecycleOwner.current
    val currentOnEvent by rememberUpdatedState(onEvent)
    LaunchedEffect(events, lifecycleOwner) {
        lifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            withContext(Dispatchers.Main.immediate) {
                events.collect { currentOnEvent(it) }
            }
        }
    }
}
```

Define it once in a shared UI module and import `LocalLifecycleOwner` from `androidx.lifecycle.compose`. Don't use `collectLatest` for events: a new event cancels the handling of the previous one.

## Root and Screen

Both live in the same file.

| Composable | Takes | Does |
|---|---|---|
| `<Screen>Root` | navigation callbacks, ViewModel | Collects state and events |
| `<Screen>Screen` | `uiState`, `onAction`, callbacks | Renders only; previewable |

```kotlin
@Composable
fun ProfileRoot(
    onGoBack: () -> Unit,
    viewModel: ProfileViewModel = koinViewModel(),
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val snackbarHostState = remember { SnackbarHostState() }

    ObserveAsEvents(viewModel.uiEvent) { event ->
        when (event) {
            ProfileUiEvent.ProfileSaved -> onGoBack()
            is ProfileUiEvent.ShowError ->
                snackbarHostState.showSnackbar(event.message.asString())
        }
    }

    ProfileScreen(
        uiState = uiState,
        snackbarHostState = snackbarHostState,
        onAction = viewModel::onAction,
        onBackClick = onGoBack,
    )
}

@Composable
fun ProfileScreen(
    uiState: ProfileUiState,
    snackbarHostState: SnackbarHostState,
    onAction: (ProfileUiAction) -> Unit,
    onBackClick: () -> Unit,
    modifier: Modifier = Modifier,
) { /* render state, forward actions */ }
```

- The Screen never receives the ViewModel or a navigator (see **kmp-navigation**).
- Every Screen has at least one `@Preview` with realistic data, wrapped in the app theme.

## UiText and UI models

`UiText` carries text that may come from a string resource. State and events use it for messages, never an already resolved resource string.

```kotlin
sealed class UiText {
    data class DynamicString(val value: String) : UiText()
    data class Resource(val resId: StringResource) : UiText()

    suspend fun asString(): String = when (this) {
        is DynamicString -> value
        is Resource -> getString(resId)
    }

    @Composable
    fun asStringComposable(): String = when (this) {
        is DynamicString -> value
        is Resource -> stringResource(resId)
    }
}
```

Values that are always dynamic, such as a user's name, stay `String`. When a domain model needs formatting (dates, units, currency), map it to a `<Model>Ui` class in the presentation layer. `java.time` and `SimpleDateFormat` don't exist in `commonMain`.

## State ownership

Application state lives in the ViewModel; don't keep it in `remember` or `rememberSaveable`. Compose-owned UI state (`LazyListState`, `ScrollState`, `PagerState`, `SnackbarHostState`) stays in composition. Collect ViewModel state with `collectAsStateWithLifecycle()`.

```kotlin
val listState = rememberLazyListState()
val showScrollToTop by remember {
    derivedStateOf { listState.firstVisibleItemIndex > 5 }
}
```

Use `derivedStateOf` for values derived from Compose-owned state that changes more often than the result. Other derivations belong in the ViewModel.

## Process death

Save only what the user would mind losing, such as form input, with `SavedStateHandle`:

```kotlin
class NoteEditorViewModel(private val savedStateHandle: SavedStateHandle) : ViewModel() {
    private val _uiState = MutableStateFlow(
        NoteEditorUiState(title = savedStateHandle["title"] ?: "")
    )

    private fun onTitleChange(title: String) {
        savedStateHandle["title"] = title
        _uiState.update { it.copy(title = title) }
    }
}
```

- Store only primitives, strings and lists of them; serialize anything structured to a `String`.
- iOS restores nothing after the app is terminated. Persist (DataStore, database) whatever must survive that.

## Side effects

First ask whether the ViewModel can do it. If an effect is needed, extract it into its own composable (`ObserveLifecycle`, `ObserveAsEvents`) to keep the Screen clean.

Platform actions (permissions, share sheet, haptics, opening a URL) go behind an interface provided by DI or an `expect`/`actual`. `LocalContext`, `LocalConfiguration` and `androidx.activity.compose.*` don't exist in `commonMain`. Avoid custom `CompositionLocal`s.

## Performance

**Stability.** Strong skipping is on by default. Mark a state class `@Stable` or `@Immutable` only when it holds types the compiler treats as unstable (such as `List`) and you never mutate them in place.

**Lazy lists.** Give items a `key` when there is a clearly unique id.

**Deferred reads.** Read fast-changing values in layout or draw, not in composition:

```kotlin
val alpha = animateFloatAsState(if (uiState.isVisible) 1f else 0f)
Box(Modifier.graphicsLayer { this.alpha = alpha.value })   // draw phase
Box(Modifier.offset { IntOffset(scrollX(), 0) })           // layout phase
```

Prefer `graphicsLayer`, the lambda form of `offset`, or `Canvas` for animations.

**TextField.** Each change is dispatched as an action and the value comes back from state. Update that state synchronously, so the cursor doesn't jump.

## Checklist: adding a screen

- [ ] `UiState`, plus `UiAction` and `UiEvent` only if needed
- [ ] ViewModel with `onAction`; events through a `Channel`
- [ ] `<Screen>Root` and `<Screen>Screen` in one file, with a preview
- [ ] Click navigation goes through callbacks, not events
- [ ] Errors mapped to `UiText`
- [ ] `SavedStateHandle` for input that must survive process death
- [ ] ViewModel registered in DI (see **kmp-di-koin**)

## NutriSport today

The code uses the `UiState` / `UiAction` / `UiEvent` names and its own `UiText` (`core:systemDesign`, `resource/`). It has no `ObserveAsEvents` yet, and screens are named `<Screen>Screen` without a `Root`. Apply these rules to new screens and migrate old ones when you touch them.

## Packages

Never create empty packages inside a source set. Empty source set folders are fine. Create a package only together with its first file, and remove it when its last file is moved or deleted (`.claude/scripts/remove-empty-packages.sh`).
