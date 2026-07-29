# Security

- Imported files are copied, never executed.
- Manifest paths are relative and validated against traversal.
- Builds are written to staging directories and atomically replaced.
- VDF values are escaped before serialization.
- SteamCMD is launched with an argument list rather than a shell command.
- Passwords and Steam Guard codes are not stored or logged.
- Executable additional files generate a warning.

SteamCMD's documented login syntax can expose a password to local process inspection while the process is running. A future direct ISteamUGC integration would remove that limitation but generally requires the game's publishing permissions.
