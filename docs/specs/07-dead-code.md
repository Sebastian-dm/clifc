# 07 – Dead code and unexposed services
Status: todo
Priority: low
Depends on: 06

## Problem
`propinject_service.py`, `proprename_service.py`, `purge_service.py` have no CLI command. `purge_service.main()` contains hard-coded local model paths and layer names. `purge()` uses mutable default arguments.

## Tasks
- [ ] For each of the three services, decide: expose as a command (`propinject`, `proprename`, `purge`) or delete. Record the decision here.
- [ ] Remove `purge_service.main()` and the `__main__` block.
- [ ] Fix mutable defaults (`purgeLayers=[]` -> `None`).
- [ ] For exposed services: command wrapper, `docs/commands.md` entry, tests (spec 01), register in `cli.py`.

## Acceptance criteria
- No service module contains hard-coded personal paths or an ad hoc `main()`.
- `docs/architecture.md` command table has no "(none yet)" rows.
