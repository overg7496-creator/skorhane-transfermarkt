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

## Client modules included in SkorHane HTML

The main application file also contains the SkorHane AI client and these UI modules:
- AI in-page football search: players, clubs, leagues, and date-filtered fixtures (fixture partitions 0 and 1).
- Comparison laboratory: up to five players or teams, side-by-side metric table, radar chart, and AI interpretation.
- Drag-and-drop tactics board: 4-3-3, 4-2-3-1, 4-4-2, 3-5-2, 3-4-3, and 5-3-2; local device save; AI tactical review.
- Football quiz: easy/medium/hard/mixed modes, 5/10/15 mixed question sets, scoring, explanations, and quizzes generated from the currently opened SkorHane page when enough data exists.
- Reports: data-based report preview, print-to-PDF, AI report request, and print-to-PDF for the latest AI answer.
- Share cards: PNG rendered in the browser with the SkorHane brand; uses Web Share when supported, otherwise downloads the image.
- Conversation history and personalized suggestions based on device-stored followed players/teams.
- Live match context includes lineups, events, team statistics, and available PitchAPI live/advanced/momentum/shots metrics.

PDF export opens the browser print dialog; choose **Save as PDF**. No separate PDF service is required. Quiz and tactics-board interactions are client-side and remain available even before the OpenAI key is configured. AI chat, AI tactical review, AI report generation, and personalized AI recommendations require `OPENAI_API_KEY`.

## Frontend validation notes

The HTML file is a single-file application. Keep all module script/style insertions before the closing `</body>` tag. The current AI module client is a classic script and relies on shared top-level functions from the main SkorHane script (for example `api`, `openPlayer`, `openMatch`, and the comparison metric helpers); do not convert only one script to `type="module"`.
