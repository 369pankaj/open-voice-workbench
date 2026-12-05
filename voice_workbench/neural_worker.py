"""Run Chatterbox in its own Python environment."""

import os
import sys


def main():
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    mode, reference, output, *options = sys.argv[1:]
    import soundfile
    import torch

    device = os.getenv("VOICE_CHATTERBOX_DEVICE", "cuda" if torch.cuda.is_available() else "cpu")
    if mode == "clone":
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        language, exaggeration = options
        model = ChatterboxMultilingualTTS.from_pretrained(device=device)
        waveform = model.generate(sys.stdin.read(), language_id=language, audio_prompt_path=reference,
                                  exaggeration=float(exaggeration))
    else:
        from chatterbox.vc import ChatterboxVC

        (audio,) = options
        model = ChatterboxVC.from_pretrained(device=device)
        waveform = model.generate(audio, target_voice_path=reference)
    soundfile.write(output, waveform.detach().cpu().squeeze(0).numpy(), model.sr, subtype="PCM_16")


if __name__ == "__main__":
    main()
