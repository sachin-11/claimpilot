#!/bin/sh
# pip-audit for CI and `make audit`. Any advisory not listed here still fails.
# Listed = no fixed release exists and the vulnerable call is not reachable from this app.
# Checked 2026-12-30. Remove a line as soon as a fixed version is out.
#
# orjson: only langgraph's Postgres *Store* and LangSmith import it; the app uses neither.
#   PYSEC-2026-4403  loads(): colliding object keys        (all versions up to 3.13.0)
#   PYSEC-2026-4405  loads(): released memoryview          (all versions up to 3.13.0)
#   PYSEC-2026-4406  dumps(): overflow on nested arrays    (all versions up to 3.13.0)
#   PYSEC-2026-4404 is not listed: pyproject.toml pins orjson below the affected 3.12.
# pillow: the bug is in ImageMath, which the app never calls.
#   CVE-2026-137940                                        (all versions up to 13.0.0)
exec pip-audit --skip-editable \
  --ignore-vuln PYSEC-2026-4403 \
  --ignore-vuln PYSEC-2026-4405 \
  --ignore-vuln PYSEC-2026-4406 \
  --ignore-vuln CVE-2026-137940
