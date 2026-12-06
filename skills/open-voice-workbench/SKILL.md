---
name: open-voice-workbench
description: Use local tools to synthesize speech, preview voices, clone or convert an authorized voice, transcribe, dub a timed script, reduce noise, or synthesize simple sound effects.
---

# Open Voice Workbench

Use `audio_status` if you need to check which engines are configured. Use absolute paths for user inputs and return the generated output paths so the user can open them.

- For polished English narration, use `neural_text_to_speech` with `puck_studio` for a lighter male voice or `bella_studio` for a brighter female voice with softened treble. These profiles use full-precision Kokoro and built-in voice processing. Standard Kokoro voices include `am_michael`, `am_adam`, `af_heart`, and `af_bella`. For basic synthetic speech, choose an eSpeak language and use `text_to_speech`. Use `preview_voices` to compare eSpeak variants, pitch, and speed.
- For Bengali narration use `neural_text_to_speech` with `bn_narrator` or `bn_storyteller`. Use `bn_orb` for the electronic Orb character. Write the text in Bengali script and spell out numbers and foreign words. If models are missing, the local `setup-bengali` command installs them.
- For neural voice cloning or conversion, use a reference the speaker has authorized and pass `authorized: true` only when permission is established. These tools need Chatterbox and cached weights.
- For transcription, use `transcribe_audio` to obtain a text file and SRT. For dubbing, translate or write the replacement dialogue and pass its ordered, non-overlapping cues to `dub_audio`. If the user has a separate background stem, pass its path as well.
- Use `clean_audio` for hiss and rumble and `sound_effect` for one of the supported presets.
