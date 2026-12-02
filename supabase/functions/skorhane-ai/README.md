# SkorHane AI Edge Function

Supabase Edge Function: `skorhane-ai`

## Deployment

- Project: `olhrzxtwpxdwsnifpnlu`
- Function URL: `https://olhrzxtwpxdwsnifpnlu.supabase.co/functions/v1/skorhane-ai`
- Runtime entrypoint: `index.ts`
- JWT verification is disabled at the gateway because the function performs its own HMAC-signed visitor-session validation. All database reads and writes use the server-side Supabase secret/service-role key; the browser receives only the publishable key.

## Required secret

Add `OPENAI_API_KEY` under Supabase Dashboard → Edge Functions → Secrets.

Optional secret:
- `SKORHANE_AI_MODEL` (defaults to `gpt-6.2-sol`; detailed replies use `gpt-6.2-astra`).

Never put `OPENAI_API_KEY`, a Supabase secret key, or a service-role key in this repository or the HTML file.

## Actions

- `session`: issue or refresh a signed visitor token.
- `new`: create a chat thread.
- `chat`: send a text/image prompt and persist the answer.
- `messages`: load a thread's message history.
- `conversations`: list the visitor's threads.
- `preferences`: read or update answer-length preferences.
- `feedback`: store thumbs-up/down feedback.

Images: JPEG, PNG, WEBP, GIF; max 5 MB each. Chat rate limit: 12 requests per visitor per 60-second window.

Web search is conditionally enabled for current news, transfers, injuries, fixtures, standings, statistics and career lookups. Cited URL annotations are persisted with assistant messages and shown as clickable source links.

## SkorHane context

The HTML client sends a compact, selected-page context when available:
- live or scheduled match: score, status, events, lineups, team statistics
- player: bio, career-season stats, transfers, injuries, market-value history, recent matches
- team: roster, recent fixtures, player metrics
- league/standings: fixture list and compact table rows

Visitor sessions are device/browser-scoped until Supabase Auth is added to the app. Current limits: 30 new sessions per IP per hour (when the edge supplies an IP header), and 12 chat requests per visitor per minute.
