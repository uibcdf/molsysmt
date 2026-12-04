# Benchmark working instructions

Follow the root `AGENTS.md` and `MOLSYSSUITE_GUIDE.md`. For performance disposition,
follow [the accepted advisory policy](../devguide/benchmarking/performance_policy.md).
Use the [shared development data guide](../devguide/shared_development_data.md)
to locate and verify benchmark inputs kept outside Git. Write temporary
benchmark outputs to an ignored run directory or private scratch.
Apply the [resource lifecycle guide](../devguide/local_resource_lifecycle.md)
when closing benchmark runs and retiring their environments and caches.

- Keep scientifically correct implementations available regardless of relative
  speed. Efficiency measurements are advisory, including comparisons with third
  parties and with earlier MolSysMT versions.
- Preserve the default 15 percent review threshold and require comparable,
  repeated measurements before reporting an attributed efficiency issue. Track
  confirmed shortcomings as improvement issues; do not hide slow measurements.
- Keep incomplete/invalid evidence unevaluable and preserve native diagnostic
  failures, baselines and artifacts. Advisory status is not a scientific pass.
- Keep numerical-correctness and data-integrity assertions mandatory in their
  owning tests. Never remove them to make a timing campaign successful.

- Require the [comparable-session contract](../devguide/benchmarking/comparable_sessions.md)
  for new comparative evidence. Check actual scientific equality before timing.
  Use importable preparation factories for native competitive cases, retain raw
  repetitions and failure artifacts, and never fork initialized native objects
  or held configuration contexts as the supported competitive execution route.
