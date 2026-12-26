# A .envrc that activates the environment on entering the folder

Raised 2026-12-26. Not interviewed.

Entering the project folder should activate the project's environment with
no manual step, through direnv.

## What the user asked for

- A `.envrc` on the user's machine, activated automatically when entering
  the folder.
- It furnishes only the virtual environment and paths. No keys, tokens or
  other secrets, now or later.

## Open before specifying

- **Committed or local?** "In the local" may mean a file kept out of git on
  this machine, or a committed `.envrc` that every checkout gets. A committed
  one would also need `direnv allow` documented in `AGENTS.md`; a local one
  needs an ignore entry (`.git/info/exclude` or `.gitignore`).
- **Which paths?** Working reading: `.venv/bin` on `PATH`, and the
  `HARALD_CONFIG` location. Check which other variables `config.py` reads
  before listing any.
- **Environment source:** activate the uv-created `.venv` (`source
  .venv/bin/activate`, or direnv's `layout python`), and whether the
  `.envrc` should create it when missing.
- **Phone:** direnv on Termux is probably not wanted, since the phone runs
  the installed app and not the dev tree. Confirm it is desktop-only.
