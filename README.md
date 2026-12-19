# FrontDesk Relay — a bilingual voice receptionist on Twilio

**Track 1 (The Voice AI Agent) entry for the Twilio Voice AI Hackathon.**

Small businesses miss calls, and in bilingual neighbourhoods they miss
them twice: the English-only phone tree loses Mandarin-speaking
customers, and the owner can't staff a front desk in two languages.
FrontDesk Relay answers a real Twilio number with a natural voice
agent that books appointments in English **or** 中文 — switching
language mid-call the moment the caller does — confirms the booking
out loud, and hands off to a human (with everything collected so far)
whenever the caller asks.

## What it does

- Answers a live phone call via **Twilio Conversation Relay**
  (Twilio handles STT/TTS/turn-taking; this server exchanges JSON
  over WebSocket and streams reply tokens sentence-by-sentence).
- Books haircuts, consultations, tables and checkups with
  deterministic slot-filling (service → day/time → name), so the
  booking flow can never hallucinate a price or a slot.
- Answers price / hours / address questions without losing the
  booking in progress.
- Detects 中文 and continues the whole conversation in Chinese.
- Handles interruptions (Conversation Relay stops TTS; the next
  prompt carries the caller's words), DTMF shortcuts
  (0 = human, 1 = haircut, 2 = consultation), cancellation, and
  human handoff with a structured `handoffData` payload.
- Optional LLM fallback (any OpenAI-compatible API) for free-form
  questions after booking. **No key required** — mock mode runs the
  full dialogue offline.

## Quick start (mock, no Twilio account, no keys)

```bash
python3 -m app.server --mock     # scripted bilingual booking call
python3 -m unittest discover -s tests -v
```

## Run it on a real number

```bash
pip install -r requirements.txt
cp .env.example .env             # fill in your values
PUBLIC_WSS_URL=wss://your-host.example/ws python3 -m app.server
python3 -m app.server --twiml    # TwiML for your number's voice webhook
```

1. Get a Twilio number with voice capability (hackathon promo credit
   covers this; Conversation Relay needs an upgraded account).
2. Host this server somewhere with a public `wss://` URL.
3. Point the number's voice webhook at `https://your-host.example/twiml`
   (or paste the `--twiml` output into a TwiML Bin).
4. Call the number and book in English, then call back and book in 中文.

## Architecture

```
Caller ──phone──▶ Twilio number ──▶ Conversation Relay (STT/TTS)
                                        │  WebSocket JSON
                                        ▼
                              app/server.py  (relay protocol,
                              sentence-chunked token streaming,
                              interrupt/DTMF/handoff handling)
                                        │
                                        ▼
                              app/agent.py   (bilingual dialogue
                              core: slot-filling, FAQ, language
                              switch, optional LLM fallback)
```

See [docs/architecture.md](docs/architecture.md) and the
[demo script](docs/demo-script.md) (<3 min, live call in first 15s).

## Configuration

All secrets come from environment variables — see `.env.example`.
Nothing secret is committed to this repo.

## License

MIT — see [LICENSE](LICENSE).
