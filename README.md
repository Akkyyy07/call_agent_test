# VANTARIS AI Voice Calling Agent

A Twilio telephone agent with speech recognition, OpenAI conversation, and spoken replies. Supports inbound calls and **consent-based** outbound calls. This is a working starter, not a production call-center platform.

## Features
- Inbound Twilio webhook `/voice`; Twilio speech recognition and TTS; OpenAI replies.
- Outbound `POST /calls` guarded by `X-Admin-Key` and `consent_confirmed: true`.
- Twilio webhook signature validation; AI disclosure; no hardcoded credentials.
- Per-call context in process memory; `/` health check; Railway deployment files.

## Run locally
1. Python 3.10+: `python -m venv .venv`, activate it, `pip install -r requirements.txt`.
2. Copy `.env.example` to `.env`; enter credentials locally, never commit `.env`.
3. Set `APP_ENV=development` and run `python app.py`.
4. Use a public HTTPS tunnel and set `PUBLIC_BASE_URL` to its exact public origin. Configure Twilio Voice webhook `POST https://your-domain/voice`.
5. For Railway, set all environment variables under Variables, deploy from GitHub, use Railway HTTPS domain for `PUBLIC_BASE_URL`, and set Twilio webhook to `https://your-domain/voice`.

## Make a consented outbound call
`curl -X POST https://your-domain/calls -H 'Content-Type: application/json' -H 'X-Admin-Key: YOUR_SECRET' -d '{"to":"+919876543210","consent_confirmed":true}'`

## Important limits
- This is **turn-based** voice using Twilio Gather and Say, not full-duplex streaming. It will have pauses; for low-latency natural conversation, use Twilio Media Streams plus a realtime voice model.
- Twilio speech recognition language is controlled by `SPEECH_LANGUAGE`. Set `hi-IN` for Hindi speech recognition, `en-IN` for English; automatic bilingual recognition is not guaranteed. Set a compatible `TWILIO_VOICE` for that language.
- Memory is in-process, so restart loses history. Use Redis/MongoDB with TTL for production and implement retention/privacy controls.
- Never use for unsolicited bulk calling. Obtain opt-in consent, disclose AI identity, honor opt-out and applicable telemarketing laws.
- Do not expose the admin key in browser code. Restrict `/calls` at the network edge, rate-limit it and add audit logging before public production deployment.
- Twilio signature checks depend on exact HTTPS URL. Ensure `PUBLIC_BASE_URL` matches the public Twilio webhook URL. `ALLOW_UNSIGNED_WEBHOOKS` is only available when `APP_ENV=development`.
- Check Twilio number voice capabilities, geo permissions, trial account restrictions, and rates before calling.
- Twilio TTS is used instead of ElevenLabs to avoid public MP3 file lifecycle and key leakage.
