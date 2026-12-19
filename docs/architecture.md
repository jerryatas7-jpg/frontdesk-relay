# Architecture

## Why Conversation Relay
Twilio owns the hard real-time parts — telephony, speech recognition,
text-to-speech, barge-in/interruption, turn detection. Our server only
exchanges JSON text messages over one WebSocket, which keeps latency
low and the codebase small enough to audit.

## Message flow
1. Caller dials the Twilio number → voice webhook returns TwiML
   `<Connect><ConversationRelay url="wss://…/ws" …/></Connect>` with a
   bilingual `welcomeGreeting`, `interruptible="speech"` and
   `dtmfDetection="true"`.
2. Twilio opens the WebSocket and sends `{"type":"setup", …}`.
3. Each finished caller utterance arrives as
   `{"type":"prompt","voicePrompt":"…","last":true}`.
4. `app/agent.py` (transport-agnostic dialogue core) returns reply
   text; `app/server.py` streams it back sentence-by-sentence as
   `{"type":"text","token":…,"last":bool}` so TTS starts speaking
   before the full reply is composed.
5. `{"type":"interrupt"}` — caller talked over the agent; Relay has
   already stopped playback, we simply wait for their next prompt.
6. Human handoff: agent sends `{"type":"end","handoffData":…}` with
   the partial booking as JSON, ready to route to a real front desk.

## Dialogue design
- **Deterministic core, LLM at the edges.** Booking, prices and
  policies come from a slot-filling state machine — they cannot be
  hallucinated. An optional OpenAI-compatible LLM only answers
  free-form questions after the booking, constrained to two short
  spoken sentences in the caller's language.
- **Language follows the caller.** Any Chinese characters in an
  utterance switch the session to 中文 (and back), including the
  confirmation summary.
- **FAQ without amnesia.** Price/hours/address questions are answered
  mid-booking without dropping collected slots.
- **Graceful failure.** Cancellation clears state; unknown input gets
  a rephrase request; DTMF gives a no-speech path (0/1/2).

## Known next steps before judging
- Verify Chinese TTS voice selection via Conversation Relay language
  config on the live account (mock mode is text-only).
- Validate `X-Twilio-Signature` on the WebSocket upgrade in
  production deployment.
- Persist bookings (currently in-memory per call) + SMS reminder via
  Twilio Messaging.
