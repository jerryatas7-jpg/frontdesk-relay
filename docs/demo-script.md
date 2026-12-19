# Demo video script (< 3 minutes, public YouTube)

Rule of the hackathon: live call working in the first 10–15 seconds.
No setup screens, no dead air, English narration/subtitles throughout.

| Time | Shot | Audio |
|---|---|---|
| 0:00–0:15 | Phone dialing the Twilio number on speaker; agent answers with bilingual greeting | Live call audio |
| 0:15–0:50 | Caller: "How much is a haircut?" → price answer → "Book me tomorrow at 3 pm" → name → spoken confirmation | Live call; caption the booking summary |
| 0:50–1:20 | Second call, caller speaks 中文： "我想预约剪发，明天三点，我叫小伟" → full Chinese confirmation | Live call; English subtitles |
| 1:20–1:45 | Caller interrupts mid-sentence ("wait — actually a consultation") and agent adapts; then "talk to a human" → handoff | Live call |
| 1:45–2:30 | Architecture diagram (docs/architecture.md) + repo page with MIT license | Narration: Conversation Relay STT/TTS, deterministic booking core, optional LLM fallback, why bilingual SME front desks |
| 2:30–2:50 | Phone number on screen for judges + repo URL | "Call it yourself — English or 中文." |

Checklist before recording:
- [ ] Real Twilio number live, server hosted on public wss://
- [ ] Test call in EN and 中文 both complete a booking
- [ ] Interruption + handoff rehearsed
- [ ] No third-party music/trademarks; captions in English
- [ ] Video public on YouTube, link + phone number in Devpost form
