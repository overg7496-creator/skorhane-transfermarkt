# SkorHane AI Edge Function

Supabase Edge Function: `skorhane-ai`

## Deployment

- Project: `olhrzxtwpxdwsnifpnlu`
- Function URL: `https://olhrzxtwpxdwsnifpnlu.supabase.co/functions/v1/skorhane-ai`
- Runtime entrypoint: `index.ts`
- Gateway JWT verification is disabled because the function validates its own HMAC-signed visitor session. Database reads and writes use the server-side Supabase secret/service-role key; the browser receives only the publishable key.
- Provider selection and response normalization run only inside this Edge Function. The existing football-data Worker is not changed.

## Zero-cost provider chain

The implementation contains **no OpenAI or paid-provider code path**. It calls only the configured providers below and never upgrades, purchases credits, or switches to a paid model. A provider's advertised free allowance can still be rate-limited and can change; once all available free capacity is exhausted, the function uses the local SkorHane context fallback or returns a retry message.

### Routing order

For deep analysis, tactics, reports, comparisons, and image analysis:

1. **Google Gemini** — `gemini-3.8-flash`; same-provider backup: `gemini-3.5-flash-lite`.
2. **Cloudflare Workers AI** — text chat: `@cf/meta/llama-3.1-8b-instruct-fast` (fast multilingual dialogue); image requests: `@cf/google/gemma-4-26b-a4b-it` (vision).
3. **Groq** — `openai/gpt-oss-120b`; same-provider backup model: `qwen/qwen3.8-27b`.
4. **Z.ai** — `glm-4.7-flash`; image input uses the free vision model `glm-4.6v-flash`.
5. **OpenRouter** — `openrouter/free` router, which selects from available free models.

For short chat, summaries, and basic recommendations, Cloudflare is tried first, followed by Gemini, Groq, Z.ai, and OpenRouter.

Model IDs are fixed in source code rather than being overrideable through secrets or request parameters. This prevents an accidental model override from routing traffic to a paid model. Do not add model-override secrets.

Cloudflare Workers AI uses a dedicated 12-second timeout; the other providers retain 8-second per-provider timeouts. The total provider chain is limited to 45 seconds. Text requests use the catalog's fast multilingual GLM-4.7-Flash model, while image requests stay on Gemma 4 26B to preserve vision support. Cloudflare requests set `options.rejectIfBusy=true`: when inference capacity is unavailable, Cloudflare can return HTTP 429 (code 3040) instead of holding the request in a capacity queue. Earlier live tests showed a client-side 408 timeout on Gemma 4 26B after 12 seconds, so the text and vision routes are deliberately separated rather than making the large vision model handle ordinary chat. Timeout failures are logged as `UPSTREAM_TIMEOUT`; any 429/408 moves to the next configured free route. Other 5xx, network failures, unsupported capabilities, malformed/empty responses, and timeouts also move to the next configured free route. A common JSON response contract is returned irrespective of provider.

If all external providers fail, the function attempts to create a deterministic summary from the current page context already sent by SkorHane (match, player, team, or league). This is explicitly labeled as a data summary, not an AI-generated analysis. When there is no usable page context, the user gets a retryable capacity message.

### Free-tier and quota notes

- **Gemini:** Google lists free input/output usage for Gemini 3.8 Flash and Gemini 3.5 Flash-Lite in the free tier. The account's actual RPM/TPM/RPD values are project/model specific; check Google AI Studio's usage and rate limits. The free tier's data may be used to improve Google's products. Do not attach billing or upgrade this project if the strict zero-cost requirement applies.
- **Cloudflare Workers AI:** Workers Free includes 10,000 Neurons/day at no charge. Text chat uses the multilingual `@cf/meta/llama-3.1-8b-instruct-fast`; image requests use `@cf/google/gemma-4-26b-a4b-it`. The model catalog publishes per-token unit pricing, but the account's Workers Free daily allocation remains the no-charge usage ceiling. When that allocation is exhausted, further operations fail on Workers Free; Workers Paid can bill usage above the free allocation. Keep the account on Workers Free and do not upgrade or add paid credits.
- **Groq:** Current published free limits for `openai/gpt-oss-120b` and `qwen/qwen3.8-27b` are 30 RPM, 1,000 RPD, 8K TPM and 200K TPD. Limits are organization-level and can change; keep the account on the Free tier and do not add a payment method or upgrade to Developer.
- **Z.ai:** The official pricing table currently lists `GLM-4.7-Flash`, `GLM-4.5-Flash`, and `GLM-4.6V-Flash` with free input/output token pricing. The public pricing page does not publish one universal numeric daily request quota; check the account's own limits and current pricing before launch. Do not add paid credits or call paid GLM models.
- **OpenRouter:** `openrouter/free` routes to models available at $0. Free variants are capped at 20 RPM and 50 RPD for an unfunded account. The higher 1,000 RPD cap requires at least $10 in purchased credits, which this zero-cost setup must not do. Free model availability can vary.

**Mistral is intentionally not included:** Mistral's official docs say Free mode includes no API usage; chat-completion API requests in Free mode fail with HTTP 402 until pay-as-you-go credits or a paid plan is enabled. It is therefore not a valid no-cost API fallback for this project.

### Required Supabase secrets

Add these in Supabase Dashboard → Edge Functions → Secrets:

| Secret name | Provider / purpose |
| --- | --- |
| `GEMINI_API_KEY` | Google AI Studio key |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account ID |
| `CLOUDFLARE_API_TOKEN` | Cloudflare API token with both Workers AI Read and Workers AI Edit permissions (required by Cloudflare for a manually created REST API token) |
| `GROQ_API_KEY` | GroqCloud Free-tier API key |
| `ZAI_API_KEY` | Z.ai key for free GLM Flash models |
| `OPENROUTER_API_KEY` | OpenRouter key for `openrouter/free` |

Official provider pages:

- [Google AI Studio API keys](https://aistudio.google.com/apikey)
- [Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/)
- [Groq Console API keys](https://console.groq.com/keys)
- [Z.ai API keys](https://z.ai/manage-apikey/apikey-list)
- [OpenRouter API keys](https://openrouter.ai/settings/keys)

Do not create `OPENAI_API_KEY`, do not add billing methods, and do not add provider credits. Never put any provider key, Supabase secret, or service-role key in GitHub or the HTML file.

### Controlled 429 failover test

A private test switch is read only from Supabase Secrets:

- Temporarily add `SKORHANE_TEST_FORCE_GEMINI_429=true`.
- Send a deep task, such as a detailed tactics or match analysis request.
- The Gemini 429 is simulated inside the Edge Function; if Cloudflare credentials and free capacity are available, success should have `provider: "cloudflare"`, `primary_provider: "gemini"`, and `fallback_used: true`.
- Remove the test secret or set it to `false` immediately after the test.

The public request body cannot set this flag. Never leave it enabled in production.

## Standard success response

Every provider (and the deterministic context fallback) uses the same frontend contract:

```json
{
  "ok": true,
  "schema_version": 1,
  "conversation_id": "uuid",
  "reply": "AI answer text or labeled cached context summary",
  "followups": ["Question 1?", "Question 2?"],
  "confidence": "Orta",
  "user_message_id": "uuid",
  "assistant_message_id": "uuid",
  "provider": "gemini",
  "primary_provider": "gemini",
  "fallback_used": false,
  "task_type": "deep_analysis",
  "model": "gemini-3.8-flash",
  "sources": [],
  "generated_at": "ISO-8601 timestamp"
}
```

Provider errors use a stable failure shape: `ok: false`, `schema_version: 1`, `error`, `code`, and `retry_after`. Existing frontend code continues reading `reply`, `followups`, `confidence`, and `sources` without knowing the provider's native response structure.

## Token and request optimization

- The model receives only the latest 8 messages; full conversation history remains stored in Supabase.
- Output token limits depend on answer-length preference (650 / 1,400 / 2,200).
- Player/team/match/league context is compacted in the HTML client.
- Short prompts begin with Cloudflare's fast multilingual text model to protect the Gemini allocation; image prompts use the vision-capable Gemma route when Cloudflare is reached.
- Current free-provider configuration does not enable paid search-grounding tools. For current facts, the assistant must use the up-to-date data supplied by SkorHane or disclose that it cannot verify live news.

## Actions

- `session`: issue or refresh a signed visitor token.
- `new`: create a chat thread.
- `chat`: send a text/image prompt and persist a generated answer.
- `messages`: load a thread's message history.
- `conversations`: list the visitor's threads.
- `preferences`: read or update answer-length preferences.
- `feedback`: store thumbs-up/down feedback.

Images: JPEG, PNG, WEBP, GIF; maximum 5 MB. Chat rate limit: 12 requests per visitor per 60-second window.

## SkorHane context and UI modules

The HTML client sends selected-page context when available:

- live/scheduled match: score, status, events, lineups, team statistics, PitchAPI live/advanced/momentum/shots values
- player: biography, season statistics, transfers, injuries, market-value history, recent matches
- team: squad, fixtures, player metrics
- league/standings: fixture list and compact table rows
- followed players/teams: local preferences for personalized recommendation prompts

Client modules in the main HTML:

- AI football search (players, clubs, leagues, date-filtered fixtures)
- Comparison lab (up to five players or teams, metric tables, radar charts)
- Tactics board (4-3-3, 4-2-3-1, 4-4-2, 3-5-2, 3-4-3, 5-3-2)
- Football quiz (difficulty modes, scoring, explanations, page-context quizzes)
- Reports (data-based preview, AI report, print-to-PDF)
- Share cards (PNG, Web Share/download)
- Conversation history and personalized suggestions

PDF export uses the browser print dialog; no external PDF service is required. Quiz and tactics-board interactions remain client-side even when all AI providers are unavailable.

## Frontend compatibility notes

The HTML file is a single-file application. Keep module scripts and styles before the closing `</body>` tag. The AI client is a classic script and relies on shared top-level functions from the main SkorHane script; do not convert only one script to `type="module"`.
