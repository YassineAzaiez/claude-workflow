---
name: kotlin-solid
description: SOLID principles for Kotlin, Android and KMP code. Use when designing or changing classes, interfaces, ViewModels, repositories or use cases, or when reviewing a diff for design problems.
---

# SOLID in Kotlin

Apply a principle when it removes a real cost: a change that touches too much, a test that cannot be written, a bug a type could have prevented. One implementation and no test seam needed means no interface yet.

## Single responsibility

A class has one reason to change.

- Smell: a ViewModel that validates, maps DTOs and formats text; a name ending in `Manager` or `Helper`.
- Fix: rules go to the domain, mapping to the data layer, formatting to a UI mapper.

## Open/closed

New cases arrive without editing working code in many places.

- Prefer a `sealed interface` with an exhaustive `when` for a closed set: the compiler lists every place to update. Leave out `else`.
- Use an interface with several implementations for an open set.
- Smell: the same `when (type)` repeated in several files; move that behaviour onto the type.

## Liskov substitution

Any implementation honours the contract of the type it stands in for.

- Smell: `TODO()`, `UnsupportedOperationException`, or an `is` check on a concrete class.
- Fakes follow the same contract as the real implementation, including errors and cancellation.

## Interface segregation

Callers depend only on what they use.

- Split a repository when its callers use disjoint halves.
- A composable takes the values and callbacks it renders, not the whole ViewModel or state.
- A single operation can be a function type or `fun interface`.

## Dependency inversion

Policy does not depend on detail.

- The domain declares interfaces; the data layer implements them; DI binds them.
- Inject collaborators, dispatchers and clocks through the constructor.
- Smell: domain or UI code importing a networking, database or Firebase type.

## Kotlin tools that usually beat a hierarchy

`data class` for values, delegation (`by`) over inheritance, higher-order functions over single-method strategy classes, classes closed unless designed for extension.
