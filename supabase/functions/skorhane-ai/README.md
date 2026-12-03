# SkorHane AI Edge Function

Supabase Edge Function: `skorhane-ai`

## Deployment

- Project: `olhrzxtwpxdwsnifpnlu`
- Function URL: `https://olhrzxtwpxdwsnifpnlu.supabase.co/functions/v1/skorhane-ai`
- Runtime entrypoint: `index.ts`
- Gateway JWT verification is disabled because the function validates its own HMAC-signed visitor session. Database reads and writes use the server-side Supabase secret/service-role key; the browser receives only the publishable key.
- AI provider selection and response normalization live in this Edge Function. The existing football-data Worker is not changed.

## Free AI providers

The function deliberately has **no OpenAI/paid-provider code path**. It never falls back to a paid API. Free-tier quotas are not unlimited; when both providers are unavailable or their free quotas are exhausted, the function returns a retryable capacity message rather than creating a bill.

### Provider routing

- Quick chat, short summaries and basic recommendations: Cloudflare Workers AI first.
- Deep analysis, tactics, reports, player/team comparisons, web-freshness queries and image analysis: Google Gemini first.
- On provider HTTP 429, 5xx, network errors, or a 9.5-second timeout, the function tries the other configured free provider.
- If neither provider can answer, the function returns HTTP 503 with `AI_CAPACITY_EXHAUSTED`.
- A standard response shape is returned regardless of the provider. The frontend always reads the same `reply`, `followups`, `confidence`, `sources`, `provider`, `model`, and message ID fields.
- Chat history sent to the model is limited to the latest 8 messages (the full conversation remains stored in Supabase).
- The current free-provider configuration does not enable live web search/grounding. The assistant must not invent current news or sources; it should use current match/player/team context supplied by SkorHane and disclose when live verification is unavailable.

### Required Supabase secrets

Add these under Supabase Dashboard → Edge Functions → Secrets:

| Secret name | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Google AI Studio API key |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account identifier |
| `CLOUDFLARE_API_TOKEN` | Cloudflare API token with the minimum Workers AI Read permission |

Create the Gemini key at [Google AI Studio](https://aistudio.google.com/apikey). Keep the Google project on the no-cost tier; do not attach billing if the zero-cost requirement is mandatory.

Create the Cloudflare token in [Cloudflare API Tokens](https://dash.cloudflare.com/profile/api-tokens) with Workers AI Read permission, then copy the account ID from the Cloudflare dashboard. Keep the account on the Workers Free plan. The free allocation is limited; do not upgrade to a paid plan or add a billing method for this setup.

Optional model overrides:

- `SKORHANE_GEMINI_MODEL` (default: `gemini-3-flash-preview`)
- `CLOUDFLARE_AI_MODEL` (default: `@cf/google/gemma-4-26b-a4b-it`)

The default Cloudflare model supports text and vision. Image analysis prefers Gemini; Cloudflare is only the fallback if Gemini fails.

### Controlled fallback test

The source contains a private test switch read only from Supabase Secrets:

- Add `SKORHANE_TEST_FORCE_GEMINI_429=true` temporarily.
- Send a deep task such as a detailed tactics or match analysis prompt.
- The Gemini attempt is simulated as HTTP 429; if Cloudflare credentials are configured and working, the response should report `provider: "cloudflare"`, `primary_provider: "gemini"`, and `fallback_used: true`.
- Remove the test secret or set it to `false` immediately after the test.

Do not enable this switch for normal users. No public request parameter can activate it.

## Actions

- `session`: issue or refresh a signed visitor token.
- `new`: create a chat thread.
- `chat`: send a text/image prompt and persist the answer.
- `messages`: load a thread's message history.
- `conversations`: list the visitor's threads.
- `preferences`: read or update answer-length preferences.
- `feedback`: store thumbs-up/down feedback.

Images: JPEG, PNG, WEBP, GIF; maximum 5 MB. Chat rate limit: 12 requests per visitor per 60-second window.

## Standard success response

All providers are normalized to one frontend contract:

```json
{
  "ok": true,
  "schema_version": 1,
  "conversation_id": "uuid",
  "reply": "AI answer text",
  "followups": ["Question 1?", "Question 2?"],
  "confidence": "Orta",
  "user_message_id": "uuid",
  "assistant_message_id": "uuid",
  "provider": "gemini",
  "primary_provider": "gemini",
  "fallback_used": false,
  "task_type": "deep_analysis",
  "model": "gemini-3-flash-preview",
  "sources": [],
  "generated_at": "ISO-8601 timestamp"
}
```

Provider errors also use a stable format: `ok: false`, `schema_version: 1`, `error`, `code`, and `retry_after`. Existing frontend code can ignore the additional metadata and continue rendering the same `reply` field.

## SkorHane context

The HTML client sends selected-page context when available:

- live or scheduled match: score, status, events, lineups, team statistics
- player: bio, career-season stats, transfers, injuries, market-value history, recent matches
- team: roster, recent fixtures, player metrics
- league/standings: fixture list and compact table rows
- followed players/teams: device-stored preferences used in personalized suggestion prompts

Visitor sessions are browser/device-scoped until Supabase Auth is added. Limits: 30 new sessions per IP per hour (when an edge IP header is available), and 12 chat requests per visitor per minute.

## Client modules included in SkorHane HTML

- AI in-page football search: players, clubs, leagues, and date-filtered fixtures (fixture partitions 0 and 1).
- Comparison laboratory: up to five players or teams, side-by-side metric table, radar chart, and AI interpretation.
- Drag-and-drop tactics board: 4-3-3, 4-2-3-1, 4-4-2, 3-5-2, 3-4-3, and 5-3-2; local device save; AI tactical review.
- Football quiz: easy/medium/hard/mixed modes, 5/10/15 mixed question sets, scoring, explanations, and quizzes generated from the currently opened SkorHane page when enough data exists.
- Reports: data-based report preview, print-to-PDF, AI report request, and print-to-PDF for the latest AI answer.
- Share cards: PNG rendered in the browser with the SkorHane brand; uses Web Share when supported, otherwise downloads.
- Conversation history and personalized suggestions based on device-stored followed players/teams.
- Live match context includes lineups, events, team statistics, and available PitchAPI live/advanced/momentum/shots metrics.

PDF export opens the browser print dialog; choose **Save as PDF**. No separate PDF service is required. Quiz and tactics-board interactions are client-side and remain available without AI provider keys.

## Frontend compatibility notes

The HTML file is a single-file application. Keep module script/style insertions before the closing `</body>` tag. The AI client is a classic script and relies on shared top-level functions from the main SkorHane script; do not convert only one script to `type="module"`.
