- **Authenticated bots: a signed-out identity leaves the pool by itself.** When a Google Meet bot finds
  its stored session signed out (`auth_session_missing`), its identity goes out of service with the
  failure, later spawns use the others, and the meeting row names it in
  `data.auth_identity_disabled`. `python -m meeting_api.bot_spawn.identity_service
  list|disable|enable` does the same by hand, from the next spawn on and without a restart. With
  every identity out of service, `POST /bots` answers 503. See
  [Authenticated bots](/authenticated-bots).
