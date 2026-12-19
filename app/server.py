"""FrontDesk Relay server: Twilio Conversation Relay over WebSocket.

Twilio handles the phone call, speech-to-text and text-to-speech; this
server only exchanges JSON messages:
  in : {"type":"setup", ...} {"type":"prompt","voicePrompt":...,"last":true}
       {"type":"interrupt", ...} {"type":"dtmf","digit":"1"}
  out: {"type":"text","token":..., "last":true} {"type":"end", ...}

Run:
  PUBLIC_WSS_URL=wss://your-host.example/ws python -m app.server
Point your Twilio number's voice webhook at http://your-host.example/twiml
(or paste the TwiML from `python -m app.server --twiml` into a TwiML Bin).

Mock mode (no Twilio, no keys):  python -m app.server --mock
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.sax.saxutils import quoteattr

from .agent import FrontDeskAgent

BUSINESS = os.environ.get("BUSINESS_NAME", "Lotus Studio")


def twiml(wss_url: str) -> str:
    greeting = FrontDeskAgent(BUSINESS).greeting()
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<Response><Connect>'
        f'<ConversationRelay url={quoteattr(wss_url)} '
        'language="en-US" interruptible="speech" dtmfDetection="true" '
        f'welcomeGreeting={quoteattr(greeting)} />'
        '</Connect></Response>')


def sentences(text: str) -> list[str]:
    """Chunk a reply into speakable tokens for lower perceived latency."""
    parts = re.split(r"(?<=[.!?。！？])\s*", text)
    return [p for p in parts if p]


async def handle(ws):
    agent = FrontDeskAgent(BUSINESS)
    async for raw in ws:
        try:
            msg = json.loads(raw)
        except (ValueError, TypeError):
            continue
        kind = msg.get("type")
        if kind == "setup":
            continue  # greeting is spoken via TwiML welcomeGreeting
        if kind == "interrupt":
            # Caller talked over us; Conversation Relay already stopped TTS.
            # Nothing to send — the next prompt carries their words.
            continue
        if kind == "dtmf":
            digit = str(msg.get("digit", ""))
            reply = agent.reply({"0": "human", "1": "haircut",
                                 "2": "consultation"}.get(digit, ""))
        elif kind == "prompt" and msg.get("last", True):
            reply = agent.reply(msg.get("voicePrompt", ""))
        else:
            continue
        chunks = sentences(reply) or [reply]
        for i, chunk in enumerate(chunks):
            await ws.send(json.dumps(
                {"type": "text", "token": chunk,
                 "last": i == len(chunks) - 1}))
        if agent.s.handoff:
            await ws.send(json.dumps(
                {"type": "end",
                 "handoffData": json.dumps(
                     {"reason": "human_handoff",
                      "booking": agent.s.booking()})}))


def serve_http(port: int, wss_url: str):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/twiml"):
                body = twiml(wss_url).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/xml")
            elif self.path.startswith("/health"):
                body = b'{"ok": true}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
            else:
                body = b"FrontDesk Relay"
                self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


async def main():
    import websockets  # pip install websockets
    port = int(os.environ.get("PORT", "8080"))
    wss_url = os.environ.get("PUBLIC_WSS_URL", f"ws://localhost:{port}/ws")
    asyncio.get_event_loop().run_in_executor(
        None, serve_http, port + 1, wss_url)
    async with websockets.serve(handle, "0.0.0.0", port):
        print(f"relay ws://0.0.0.0:{port}  twiml http://0.0.0.0:{port+1}/twiml")
        await asyncio.Future()


def mock():
    agent = FrontDeskAgent(BUSINESS)
    print("AGENT:", agent.greeting())
    script = ["Hi, how much is a haircut?",
              "I'd like a haircut tomorrow at 3 pm",
              "My name is Wei",
              "谢谢，明天见！"]
    for line in script:
        print("CALLER:", line)
        print("AGENT:", agent.reply(line))
    print("BOOKING:", json.dumps(agent.s.booking(), ensure_ascii=False))


if __name__ == "__main__":
    if "--mock" in sys.argv:
        mock()
    elif "--twiml" in sys.argv:
        print(twiml(os.environ.get("PUBLIC_WSS_URL",
                                   "wss://your-host.example/ws")))
    else:
        asyncio.run(main())
