# integrations/telephony

`miva_telephony`: carrier adapters that turn a provider's WebSocket media stream into MIVA's
`Transport` interface (20 ms, 16 kHz frames in; agent audio, clear-on-barge-in out).

- `plivo.py`: Plivo Audio Streams, bidirectional, mu-law 8 kHz; answer XML builder.
- `exotel.py`: Exotel AgentStream Voicebot applet, PCM16 8/16/24 kHz, whole-frame chunks.
- `outbound.py`: gate that every outbound call passes before dialling (consent for the purpose,
  DND scrub for promotional, registered sender, calling window).

Written from the providers' public docs and unit-tested with recorded message shapes. **Not yet
tested on a live call**: that needs an account and numbers, which need the owner's spend approval
(blocker B2). Hang-up and transfer use each provider's REST call API and are injected as hooks.
