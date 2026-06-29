"""Services package: cross-cutting helpers used across feature modules.

- security.py      -> password hashing + JWT
- ratelimit.py     -> Redis-backed login bruteforce protection
- notifications/   -> TokenSender ABC + EmailSender / ConsoleSender channels
- cleanup.py       -> stale-user / old-post deletion (workers + admin handle)
"""
