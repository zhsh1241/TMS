---
name: tdd-workflow
description: Apply red-green-refactor discipline for backend and persistence changes.
---

1. Write or update a failing test.
2. Implement the minimal change.
3. Refactor under green tests.
4. Re-run `python -m pytest` and the repo gate.
