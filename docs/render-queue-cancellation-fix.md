# Blender render queue cancellation fix

Date: 2026-12-05

## Root cause

The render coordinator submitted all 24 Blender scene jobs to a bounded `ThreadPoolExecutor`, then called `executor.shutdown(wait=True, cancel_futures=True)`. Python cancelled every scene job that had not started yet. Only the first batch of up to four scenes could finish, after which reading the remaining futures raised `concurrent.futures.CancelledError`.

## Correction

The coordinator now calls `executor.shutdown(wait=True)` so queued scene jobs are allowed to start and finish. The contract test asserts that shutdown waits and that `cancel_futures=True` is absent.

## Verification

- Fast contract and policy workflow passed on commit `4cb2de267cd4ded145f280c74dadd2d4ca9e3be1` (run #405).
- A dedicated full preview render is triggered by this documentation commit. Its MP4 and visual quality still require independent inspection before the pipeline can be called successful.
- Publishing remains disabled; no merge or deployment is performed.
