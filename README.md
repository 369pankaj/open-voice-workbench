# Open Voice Workbench

Open Voice Workbench is a free, MIT-licensed audio toolkit for Codex, Claude Code, and Google Antigravity. The core tools run locally with Python, eSpeak NG, and FFmpeg. Optional models add speech recognition, reference-voice synthesis, and voice conversion. There is no ElevenLabs account or API key to configure.

| Workflow | Local implementation |
| --- | --- |
| Narration and voice previews | Offline Kokoro neural voices for English, SYSPIN VITS voices for Bengali, and eSpeak NG with adjustable rate and pitch |
| Reference-voice synthesis and speech-to-speech | Chatterbox Multilingual and Voice Conversion |
| Transcription | whisper.cpp creates plain text and timed SRT |
| Audio cleanup | FFmpeg reduces steady noise and low-frequency rumble |
| Timed dubbing | Replacement dialogue from a supplied script, with an optional separate background track |
| Sound effects | Procedural rain, wind, rumble, chime, and alarm WAVs |

The eSpeak voices sound synthetic. Voice previews use explicit controls. Dubbing takes already translated cues, cleanup targets steady noise, and effects come from the listed presets.

## Run locally

Install Python 3.10 or newer, eSpeak NG, and FFmpeg. On Termux, use `pkg install python espeak ffmpeg`. On Windows, use `python` in place of `python3` if needed and point the MCP client at that executable.

```sh
python3 run.py status
python3 run.py tools
python3 run.py call text_to_speech '{"text":"Welcome to Open Voice Workbench."}'
python3 run.py call text_to_speech '{"text":"नमस्ते, आपका स्वागत है।","voice":"hi"}'
python3 run.py call preview_voices '{"text":"Try this voice.","profiles":[{"voice":"en-us","pitch":36},{"voice":"en+f2","rate":150}]}'
python3 run.py call sound_effect '{"preset":"rain","seconds":6}'
python3 run.py call dub_audio '{"segments":[{"start_ms":300,"end_ms":2800,"text":"Bienvenue à bord."}],"voice":"fr"}'
```

Every audio job returns an absolute path. Outputs go to a new folder per job under `${XDG_DATA_HOME:-$HOME/.local/share}/open-voice-workbench`. Set `VOICE_OUTPUT_DIR` to choose a different location, such as a folder shared with your media player. Pass a JSON file through stdin with `python3 run.py call TOOL - < arguments.json`.

## Connect an agent

The bundled plugins launch the same MCP server over stdio. Pass absolute paths for audio inputs in an agent session.

| Client | Local installation |
| --- | --- |
| Codex CLI | Run `codex plugin marketplace add "$PWD"` from the checkout, then `codex plugin add open-voice-workbench@open-voice-workbench-local`. Restart the running session. |
| ChatGPT desktop | Open the checkout as a local project, then select **Open Voice Workbench** from the project's Plugins Directory. The checkout contains a repo marketplace and a portable plugin manifest. |
| Claude Code | In this directory, run `claude --plugin-dir "$PWD"` to load the plugin in a session. |
| Google Antigravity | Run `agy plugin validate .` and `agy plugin install .`. Enable the plugin and check `/mcp` in the CLI or the IDE MCP settings. |

Desktop configuration and examples are in the [OpenAI plugin packaging guide](https://developers.openai.com/plugins/build/plugins#install-a-local-plugin-manually), [Claude Code plugin reference](https://code.claude.com/docs/en/plugins/manifest-reference), and [Antigravity plugin guide](https://antigravity.google/docs/build-plugins). ChatGPT web requires a reachable HTTPS MCP endpoint. This repository runs over local stdio and is intended for local clients.

For model calls that take more than a minute, raise the MCP tool timeout in the client. To configure a standalone Codex MCP entry, run `codex mcp add open-voice-workbench -- python3 "$PWD/run.py" mcp` and set `tool_timeout_sec = 1800` under `[mcp_servers.open-voice-workbench]` in Codex's config. Use either the plugin or the standalone entry in a session to avoid duplicate tools. Set model environment variables in the shell that launches the client or in that server's local MCP configuration. Neural tools can take substantially longer on CPU.

## Optional local engines

### Bengali studio voices

With `sherpa-onnx-offline-tts` and FFmpeg installed, run `python3 run.py setup-bengali` once. It downloads and verifies the two Bengali models and their attribution files. It uses `~/.cache/open-voice-workbench/bengali/` by default. Set `VOICE_BENGALI_MODELS` to use a different location.

| Voice | Use |
| --- | --- |
| `bn_narrator` | Male studio narration |
| `bn_storyteller` | Female studio narration |
| `bn_orb` | Male character voice with short echoes and modulation inspired by Champak’s Orb |

```sh
python3 run.py call neural_text_to_speech '{"text":"অনেক বছর আগে এক ছোট্ট গ্রামে থাকত চম্পক।","voice":"bn_narrator"}'
python3 run.py call neural_text_to_speech '{"text":"মানুষ শনাক্ত। প্রথম যোগাযোগ।","voice":"bn_orb"}'
```

Use Bengali script and spell out numbers and English words. The tool accepts `AI` and reads it as `এআই`. All three voices render 48 kHz, 24-bit WAVs locally after setup. The voices use the [SYSPIN male](https://huggingface.co/SYSPIN/vits_Bengali_Male) and [SYSPIN female](https://huggingface.co/SYSPIN/vits_Bengali_Female) models from SPIRE Lab at IISc Bengaluru, through the [male](https://huggingface.co/codebucketsolutions/bolo-syspin-bengali-male) and [female](https://huggingface.co/codebucketsolutions/bolo-syspin-bengali-female) ONNX exports. The model weights carry MIT terms and the training data carries CC BY 4.0 terms.

### Natural English narration with Kokoro

Download a `sherpa-onnx-offline-tts` build for your platform and the [Kokoro v1.0 model bundle](https://k2-fsa.github.io/sherpa/onnx/tts/pretrained_models/kokoro.html). Use release 2.0.3 or compatible. On ARM64 Termux, choose the [Android aarch64 Termux shared build](https://github.com/k2-fsa/sherpa-onnx/releases/tag/v2.0.3). Keep the runtime's shared libraries beside the executable as distributed.

Workbench checks for the executable on PATH and for a cached copy under `~/.cache/open-voice-workbench/kokoro/runtime/bin/`. It looks for model files under `~/.cache/open-voice-workbench/kokoro/model/`. Both paths respect `XDG_CACHE_HOME`. To use extracted folders in other locations, set the environment variables below.

```sh
export VOICE_SHERPA_TTS_BIN=/absolute/path/to/sherpa-onnx-offline-tts
export VOICE_KOKORO_MODEL=/absolute/path/to/kokoro-int8-multi-lang-v1_0
python3 run.py call neural_text_to_speech '{"text":"At midnight, the sky turned crimson.","voice":"am_michael","speed":0.95}'
```

The standard voices are `am_michael`, `am_adam`, `af_heart`, and `af_bella`. The neural tool runs offline after setup and reports a setup error if its runtime or model is missing.

#### Puck Studio and Bella Studio

Select `puck_studio` for a lighter male narrator or `bella_studio` for a brighter female narrator with softened treble. Both profiles use the full-precision bundle, voice-specific EQ, gentle compression, and 48 kHz, 24-bit WAV output.

Download the full-precision `kokoro-multi-lang-v1_0.tar.bz2` from the Kokoro v1.0 bundle page. Extract it to `~/.cache/open-voice-workbench/kokoro/` or set `VOICE_KOKORO_STUDIO_MODEL` to the extracted directory containing `model.onnx`. Install FFmpeg for the voice processing.

```sh
python3 run.py call neural_text_to_speech '{"text":"At midnight, the sky turned crimson.","voice":"puck_studio"}'
python3 run.py call neural_text_to_speech '{"text":"At midnight, the sky turned crimson.","voice":"bella_studio"}'
```

### Transcription with whisper.cpp

Build or install `whisper-cli` and download a compatible model using the [whisper.cpp instructions](https://github.com/ggml-org/whisper.cpp#quick-start). Choose a multilingual model if you need languages other than English.

The server looks for `whisper-cli` on PATH and also checks `$XDG_CACHE_HOME/open-voice-workbench` (default `~/.cache/open-voice-workbench`) for `whisper-cli` and `ggml-tiny.en.bin`. Use the environment variables to select another binary or model.

```sh
export VOICE_WHISPER_BIN=/absolute/path/to/whisper-cli
export VOICE_WHISPER_MODEL=/absolute/path/to/ggml-tiny.en.bin
python3 run.py call transcribe_audio '{"audio":"/absolute/path/to/recording.wav","language":"en"}'
```

### Reference-voice synthesis and conversion with Chatterbox

On a machine with supported PyTorch builds, create a separate Python 3.11 environment and install [Chatterbox](https://github.com/resemble-ai/chatterbox). This project does not require PyTorch for the core tools.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install chatterbox-tts==0.1.7
.venv/bin/python -c 'from chatterbox.mtl_tts import ChatterboxMultilingualTTS; ChatterboxMultilingualTTS.from_pretrained(device="cpu")'
.venv/bin/python -c 'from chatterbox.vc import ChatterboxVC; ChatterboxVC.from_pretrained(device="cpu")'
export VOICE_CHATTERBOX_PYTHON="$PWD/.venv/bin/python"
python3 run.py call voice_clone '{"text":"This is a local voice test.","reference":"/absolute/path/to/voice.wav","authorized":true}'
python3 run.py call voice_convert '{"audio":"/absolute/path/to/dialogue.wav","reference":"/absolute/path/to/voice.wav","authorized":true}'
```

The setup commands above fetch the weights. The worker uses the cached weights offline by default. Set `VOICE_CHATTERBOX_DEVICE` to override automatic CUDA/CPU selection. Use a clean recording of a speaker who authorized the use and set `authorized` accordingly. Chatterbox applies its own audio watermark. Native Chatterbox execution on Android/Termux has not been verified.

## Design reference

[Reverse Engineer Anything](https://github.com/morluto/rea) v7.0.0 inspected the [public ElevenLabs OpenAPI document](https://api.elevenlabs.io/openapi.json) offline. The inventory found 583 declared operations in the inspected snapshot. The speech, voice preview, voice enrollment, audio conversion, transcription, dubbing, isolation, and sound generation declarations provided the workflow map. The MCP schemas and engine implementations in this repository were written independently. The repository license covers this project's code. eSpeak NG, FFmpeg, whisper.cpp, Chatterbox, sherpa-onnx, and downloaded model weights retain their upstream terms.

```sh
curl -fL https://api.elevenlabs.io/openapi.json -o /tmp/elevenlabs-openapi.json
npx --yes --package=rea-agents@7.0.0 rea inspect-api-contract /tmp/elevenlabs-openapi.json --detail complete --json
```
