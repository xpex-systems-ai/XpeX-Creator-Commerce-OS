# XPeX Creator Studio — GENESIS 003 AI Creative Factory

Base: feat/xpex-genesis-002-creative-engine @ befcb0e880ffbd0978c6533272f2905869ddf7ef.
Isolated implementation. No deploy, merge, posting, scheduling, API purchases, subscriptions, or provider calls from the app.

## Eligibility (2026-12-26)

| Engine | Decision |
|---|---|
| Browser Canvas and MediaRecorder | Enabled; device compute only, PNG 720x1280 and WebM, procedural 3D |
| Blender 4.3.2 + FFmpeg 7.1.6 | Local adapter tested, no downloads, export .blend, PNG, H.264 MP4; optional existing audio |
| OS Portuguese local speech | Conditional; only voices with localService true; preview only, not captured |
| Piper 1.9+ | Optional local adapter, no runtime/model installed or validated here. Requires explicit license confirmation and locally supplied ONNX/config |
| ComfyUI | Not enabled; model, license and hardware not verified |
| fal | Account read-only status: balance_exhausted, uploads and generation disabled |
| HeyGen | Free account: standard videos 0/3 remaining; Video Agent 1/1 remaining in connector account, not a guarantee of API entitlement; no use |
| Runway | API credits billed, no verified free allocation; disabled |

Local software is free of new provider/API charges; hardware, electricity, and internet are not guaranteed cost-free. No new hardware, downloads, paid endpoints, or provider subscriptions are requested. AI image/video generation, human characters, lip-sync, and natural PT-BR model synthesis are NOT homologated. Geometry is algorithmic, not AI. The local Blender cover is the first rendered frame (title stays in manifest; browser cover has typography).

References:
- https://www.blender.org/about/license/
- https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/API_PYTHON.md
- https://github.com/comfyanonymous/ComfyUI
- https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisVoice/localService
- https://fal.ai/pricing
- https://docs.heygen.com/docs/credits
- https://docs.dev.runwayml.com/guides/pricing/
- https://docs.github.com/en/actions/concepts/billing-and-usage (standard public-repo runner free)

## Browser
Open /xpex-commerce/factory on an authorized local development instance. Existing access-policy gate retained; CSP blocks network connections. Media stays in browser memory, export is a download only. Import only media you have rights to. Render 1–60 seconds; keep tab visible. Codec and local Portuguese voice depend on device/browser. Browser narrations are previews; import a real audio file to include narration in the video.

## Local CLI
Requires previously installed Blender and FFmpeg. No installer/download/network access is invoked. New output directory only; existing output is never overwritten.
```sh
python3 scripts/xpex-factory/factory_runner.py scripts/xpex-factory/sample.json my-output --draft
python3 scripts/xpex-factory/factory_runner.py manifest.json my-output-full --audio narration.wav
```
Draft: max 4 seconds, 180x320 at 6fps. Final: 720x1280 at 24fps, up to 60 seconds; render time depends on local CPU and max 2h per Blender invocation. H.264 video, optional AAC (audio is trimmed or padded); no audio if not provided.
Piper adapter (not validated): use an installed Piper 1.9+ runtime and compatible voice files only after reviewing model/dataset license: add --piper-model /path/to/voice.onnx --confirm-voice-license instead of --audio. No model acquisition automatic.

## Evidence
Local draft: 1 second, 6 different-time frames, 180x320 H.264, AAC test speech, duration 1.000 s as verified by ffprobe. Initial Blender attempt failed due to missing OpenImageDenoise; disabled optional denoiser and rerendered successfully. Outputs: scene.blend (509428 bytes), cover.png (146422), animation.mp4 (63661). Generated evidence.json includes SHA-256. Test speech is an English diagnostic signal, not a production Portuguese narration; no music. Four Python tests passed. Full-res 60-second render and full application build not claimed. Browser test provided; actual run status must be checked independently. Standard public repository GitHub Actions runner only, without artifact uploads.

## Security
No provider credentials, external APIs, trackers or publishing endpoints. Strict manifest schema, bounded duration/text, only predefined geometry/colors, no shell evaluation, restricted FFmpeg audio input protocols, no overwrite. Existing preview deployment changes are outside scope.
