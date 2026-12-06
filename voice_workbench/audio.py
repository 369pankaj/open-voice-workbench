"""Render audio using locally installed engines."""

import contextlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import wave


def executable(name, *alternatives):
    for candidate in (name, *alternatives):
        location = shutil.which(candidate)
        if location:
            return location
    raise ValueError(f"Install {name} and put it on PATH.")


def run(command, *, speech=None, timeout=300):
    try:
        return subprocess.run(
            command, input=speech, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", check=True, timeout=timeout,
        ).stdout
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"{Path(command[0]).name} exceeded {timeout} seconds.") from error
    except subprocess.CalledProcessError as error:
        raise ValueError(error.stderr.strip()[-2000:] or f"{command[0]} failed.") from error


def settings():
    kokoro = kokoro_model()
    studio = kokoro_model(studio=True)
    bengali = bengali_model_root()
    return {
        "espeak": shutil.which("espeak-ng") or shutil.which("espeak"),
        "ffmpeg": shutil.which("ffmpeg"),
        "whisper": shutil.which(whisper_bin()),
        "whisper_model": whisper_model(),
        "chatterbox_python": os.getenv("VOICE_CHATTERBOX_PYTHON"),
        "kokoro": shutil.which(sherpa_tts_bin()),
        "kokoro_model": str(kokoro) if kokoro.is_dir() else None,
        "kokoro_studio_model": str(studio) if (studio / "model.onnx").is_file() else None,
        "bengali_models": {
            path.name: str(path) for path in (bengali / "male", bengali / "female")
            if (path / "model.onnx").is_file() and (path / "tokens.txt").is_file()
        },
        "output_directory": str(output_root()),
    }


def cache_root():
    root = Path(os.getenv("XDG_CACHE_HOME", Path.home() / ".cache")).expanduser()
    return root / "open-voice-workbench"


def cached(name):
    path = cache_root() / name
    return str(path.resolve()) if path.is_file() else None


def whisper_bin():
    return (os.getenv("VOICE_WHISPER_BIN") or shutil.which("whisper-cli")
            or cached("whisper-cli") or "whisper-cli")


def whisper_model():
    return os.getenv("VOICE_WHISPER_MODEL") or cached("ggml-tiny.en.bin")


def output_root():
    default = Path(os.getenv("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return Path(os.getenv("VOICE_OUTPUT_DIR", default / "open-voice-workbench")).expanduser().resolve()


@contextlib.contextmanager
def job():
    root = output_root()
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="audio-", dir=root))
    try:
        yield folder
    except BaseException:
        shutil.rmtree(folder)
        raise


def source(value):
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"Local file does not exist: {path}")
    return path


def media(path):
    # Explicit demuxers keep playlists and concat scripts out of media inputs.
    formats = "wav,mp3,flac,ogg,matroska,webm,mov,mp4,m4a,aac,aiff"
    return ["-protocol_whitelist", "file", "-format_whitelist", formats, "-i", str(path)]


def ffmpeg(*args):
    run([executable("ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "error", *map(str, args)])


def result(**files):
    return {name: str(path) for name, path in files.items()}


def list_voices():
    lines = run([executable("espeak-ng", "espeak"), "--voices"]).splitlines()[1:]
    voices = []
    for line in lines:
        parts = line.split()
        if len(parts) >= 5:
            voices.append({"id": parts[1], "name": parts[3].replace("_", " ")})
    return {"voices": voices}


def render_speech(path, text, voice, rate, pitch):
    if not text.strip():
        raise ValueError("Enter text to synthesize.")
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:\+[A-Za-z0-9_-]+)?", voice):
        raise ValueError("Use a language code or eSpeak voice variant, such as en-us or en+f2.")
    run([
        executable("espeak-ng", "espeak"), "-b", "1", "-v", voice,
        "-s", str(rate), "-p", str(pitch), "-w", str(path), "--stdin",
    ], speech=text)


def speak(text, voice="en-us", rate=165, pitch=50):
    with job() as folder:
        output = folder / "speech.wav"
        render_speech(output, text, voice, rate, pitch)
        return result(audio=output)


KOKORO_VOICES = {
    "af_heart": 3, "af_bella": 2, "am_adam": 11, "am_michael": 16,
    "puck_studio": 18, "bella_studio": 2,
}
KOKORO_STUDIO_FILTERS = {
    "puck_studio": (
        "highpass=f=72,equalizer=f=195:t=q:w=0.9:g=-1.3,"
        "equalizer=f=1850:t=q:w=0.85:g=2.2,highshelf=f=4700:t=q:w=0.7:g=-5.5,lowpass=f=9600"
    ),
    "bella_studio": (
        "highpass=f=82,equalizer=f=235:t=q:w=0.9:g=-2.0,"
        "equalizer=f=1700:t=q:w=0.85:g=2.5,highshelf=f=4200:t=q:w=0.7:g=-8.5,lowpass=f=8750"
    ),
}
BENGALI_VOICES = {
    "bn_narrator": ("male", "highpass=f=72,highshelf=f=4900:t=q:w=0.7:g=-3.2"),
    "bn_storyteller": ("female", "highpass=f=80,highshelf=f=4550:t=q:w=0.7:g=-4.4"),
    "bn_orb": (
        "male",
        "highpass=f=220,lowpass=f=4400,tremolo=f=64:d=0.12,"
        "aecho=0.85:0.80:8.5|68|145|230:0.12|0.22|0.10|0.04",
    ),
}


def sherpa_tts_bin():
    return (os.getenv("VOICE_SHERPA_TTS_BIN") or cached("kokoro/runtime/bin/sherpa-onnx-offline-tts")
            or "sherpa-onnx-offline-tts")


def kokoro_model(*, studio=False):
    base = cache_root() / "kokoro"
    regular = Path(os.getenv("VOICE_KOKORO_MODEL", base / "model")).expanduser()
    if not studio:
        return regular.resolve()
    default = regular if (regular / "model.onnx").is_file() else base / "kokoro-multi-lang-v1_0"
    return Path(os.getenv("VOICE_KOKORO_STUDIO_MODEL", default)).expanduser().resolve()


def bengali_model_root():
    return Path(os.getenv("VOICE_BENGALI_MODELS", cache_root() / "bengali")).expanduser().resolve()


def finish_studio_speech(raw, output, filters):
    ffmpeg(*media(raw), "-af",
           f"{filters},acompressor=threshold=0.12:ratio=1.5:attack=16:release=105:makeup=1.06,"
           "alimiter=limit=0.84:level=0:latency=1",
           "-ar", 48000, "-c:a", "pcm_s24le", output)
    raw.unlink()


def neural_speech(text, voice="am_michael", speed=None):
    if voice in BENGALI_VOICES:
        return bengali_speech(text, voice, speed)
    return kokoro_speech(text, voice, speed)


def bengali_speech(text, voice, speed):
    speaker, filters = BENGALI_VOICES[voice]
    model = bengali_model_root() / speaker
    weights, tokens = model / "model.onnx", model / "tokens.txt"
    if not weights.is_file() or not tokens.is_file():
        raise ValueError(f"Bengali model files are missing in {model}. Run python3 run.py setup-bengali.")
    punctuation = str.maketrans({"“": '"', "”": '"', "’": "'", "—": "-", "–": "-", "…": "...",
                                 "\u200c": "", "\u200d": ""})
    text = unicodedata.normalize("NFC", " ".join(text.split()).translate(punctuation))
    text = re.sub(r"\bAI\b", "এআই", text, flags=re.IGNORECASE)
    allowed = {line.rpartition(" ")[0] for line in tokens.read_text(encoding="utf-8").splitlines()}
    if not any("অ" <= char <= "হ" for char in text) or any(char not in allowed for char in text):
        raise ValueError("Enter Bengali script. Spell out numbers and foreign words in Bengali.")
    if speed is None:
        speed = 1.08 if voice == "bn_orb" else 0.96
    with job() as folder:
        raw, output = folder / "unprocessed.wav", folder / f"{voice}.wav"
        run([executable(sherpa_tts_bin()), "--debug=false", "--num-threads=2",
             f"--vits-model={weights}", f"--vits-tokens={tokens}",
             f"--speed={speed}", f"--output-filename={raw}", "--", text])
        if not raw.is_file() or raw.stat().st_size <= 44:
            raise ValueError("The Bengali model did not produce speech for this text.")
        finish_studio_speech(raw, output, filters)
        return result(audio=output)


def kokoro_speech(text, voice="am_michael", speed=None):
    text = text.strip()
    if not text:
        raise ValueError("Enter text to synthesize.")
    binary = executable(sherpa_tts_bin())
    filters = KOKORO_STUDIO_FILTERS.get(voice)
    model = kokoro_model(studio=filters is not None)
    weights = model / "model.onnx"
    quantized = model / "model.int8.onnx"
    if filters is None and quantized.is_file():
        weights = quantized
    if filters and not weights.is_file():
        raise ValueError("The studio voices require the full-precision Kokoro v1.0 model.onnx. "
                         f"Set VOICE_KOKORO_STUDIO_MODEL to its directory. Checked {model}.")
    files = {"model": weights, "voices": model / "voices.bin",
             "tokens": model / "tokens.txt", "lexicon": model / "lexicon-us-en.txt"}
    if not all(path.is_file() for path in files.values()):
        raise ValueError(f"Kokoro v1.0 model files are missing in {model}. See the setup guide.")
    if speed is None:
        speed = 0.94 if filters else 1
    with job() as folder:
        output = folder / "kokoro.wav"
        raw = folder / "unprocessed.wav" if filters else output
        run([binary, "--debug=false", "--num-threads=2",
             *(f"--kokoro-{key}={path}" for key, path in files.items()),
             f"--sid={KOKORO_VOICES[voice]}", f"--speed={speed}", f"--output-filename={raw}",
             "--", text])
        if not raw.is_file() or raw.stat().st_size <= 44:
            raise ValueError("Kokoro did not produce speech for this text.")
        if filters:
            finish_studio_speech(raw, output, filters)
        return result(audio=output)


def preview_voices(text, profiles):
    with job() as folder:
        previews = []
        for index, profile in enumerate(profiles, 1):
            output = folder / f"preview-{index}.wav"
            voice = profile.get("voice", "en-us")
            rate = profile.get("rate", 165)
            pitch = profile.get("pitch", 50)
            render_speech(output, text, voice, rate, pitch)
            previews.append({"audio": str(output), "voice": voice, "rate": rate, "pitch": pitch})
        return {"previews": previews}


def clean_audio(audio, reduction_db=12):
    audio = source(audio)
    with job() as folder:
        output = folder / "clean.wav"
        ffmpeg(*media(audio), "-map", "0:a:0", "-af", f"highpass=f=65,afftdn=nr={reduction_db}:tn=1",
               "-c:a", "pcm_s16le", output)
        return result(audio=output)


EFFECTS = {
    "rain": ("anoisesrc=color=pink:amplitude=0.45", "highpass=f=650,lowpass=f=5500"),
    "wind": ("anoisesrc=color=brown:amplitude=0.75", "lowpass=f=800,tremolo=f=0.6:d=0.8"),
    "rumble": ("anoisesrc=color=brown:amplitude=0.65", "lowpass=f=180,tremolo=f=2:d=0.65"),
    "chime": ("sine=frequency=880", "aecho=0.8:0.7:65|135:0.45|0.25"),
    "alarm": ("sine=frequency=660", "tremolo=f=4:d=0.95"),
}


def sound_effect(preset, seconds=3, seed=42):
    signal, filters = EFFECTS[preset]
    if signal.startswith("anoisesrc"):
        signal += f":seed={seed}"
    with job() as folder:
        output = folder / f"{preset}.wav"
        fade = min(0.35, seconds / 4)
        ffmpeg("-f", "lavfi", "-i", signal, "-af",
               f"{filters},afade=d={fade},afade=t=out:st={seconds-fade}:d={fade}",
               "-t", seconds, "-ar", 44100, "-c:a", "pcm_s16le", output)
        return result(audio=output)


def transcribe(audio, language="auto"):
    audio = source(audio)
    model_path = whisper_model()
    if not model_path:
        raise ValueError("Set VOICE_WHISPER_MODEL to the path of a local whisper.cpp model.")
    if not re.fullmatch(r"auto|[a-z]{2,3}", language):
        raise ValueError("Set language to auto or a lowercase language code.")
    model = source(model_path)
    whisper = executable(whisper_bin())
    with job() as folder, tempfile.TemporaryDirectory() as temp:
        normalized = Path(temp) / "input.wav"
        ffmpeg(*media(audio), "-map", "0:a:0", "-ar", 16000, "-ac", 1, "-c:a", "pcm_s16le", normalized)
        stem = folder / "transcript"
        run([whisper, "-m", str(model), "-f", str(normalized), "-l", language,
             "-otxt", "-osrt", "-of", str(stem)], timeout=1800)
        text_file, srt = stem.with_suffix(".txt"), stem.with_suffix(".srt")
        if not text_file.is_file() or not srt.is_file():
            raise ValueError("whisper.cpp did not produce both transcript files.")
        return result(transcript=text_file, subtitles=srt)


def atempo(ratio):
    # Keep each stage at 2x or lower to avoid FFmpeg's faster sample-skipping mode.
    stages = []
    while ratio > 2:
        stages.append("atempo=2")
        ratio /= 2
    stages.append(f"atempo={ratio:.8f}")
    return ",".join(stages)


def dub(segments, voice="en-us", background=None):
    last_end = 0
    for cue in segments:
        if cue["start_ms"] < last_end or cue["end_ms"] <= cue["start_ms"]:
            raise ValueError("Cues must be ordered, positive-length, and non-overlapping.")
        last_end = cue["end_ms"]
    background = source(background) if background else None
    with job() as folder, tempfile.TemporaryDirectory() as temp:
        track = Path(temp) / "track.wav"
        with wave.open(str(track), "wb") as timeline:
            timeline.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            position = 0
            for cue in segments:
                raw, fitted = Path(temp) / "raw.wav", Path(temp) / "fitted.wav"
                render_speech(raw, cue["text"], cue.get("voice", voice), 165, 50)
                with wave.open(str(raw)) as rendered:
                    duration = rendered.getnframes() / rendered.getframerate()
                length = cue["end_ms"] - cue["start_ms"]
                speed = max(1, duration * 1000 / length)
                if speed > 4:
                    raise ValueError(f"Cue at {cue['start_ms']} ms needs more than 4x speed. Shorten its text or lengthen the cue.")
                ffmpeg("-y", *media(raw), "-af", f"{atempo(speed)},apad", "-t", length / 1000,
                       "-ar", 24000, "-ac", 1, "-c:a", "pcm_s16le", fitted)
                start = cue["start_ms"] * 24
                timeline.writeframes(b"\0\0" * (start - position))
                with wave.open(str(fitted)) as clip:
                    frames = clip.readframes(length * 24)
                timeline.writeframes(frames.ljust(length * 48, b"\0"))
                position = start + length * 24
        output = folder / "dub.wav"
        if background is None:
            shutil.move(track, output)
        else:
            ffmpeg(*media(track), *media(background), "-filter_complex",
                   "[0:a]aformat=channel_layouts=stereo[voice];"
                   "[1:a]aformat=channel_layouts=stereo,volume=0.22[bed];"
                   "[voice][bed]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95:level=0:latency=1[mix]",
                   "-map", "[mix]", "-c:a", "pcm_s16le", output)
        return result(audio=output)


def neural(mode, reference, authorized, text=None, language="en", exaggeration=0.5, audio=None):
    if not authorized:
        raise ValueError("Confirm you have permission to use the reference voice.")
    interpreter = os.getenv("VOICE_CHATTERBOX_PYTHON")
    if not interpreter:
        raise ValueError("Set VOICE_CHATTERBOX_PYTHON to a Python environment with Chatterbox installed.")
    reference = source(reference)
    audio = source(audio) if audio is not None else None
    if text is not None and not text.strip():
        raise ValueError("Enter text to synthesize.")
    with job() as folder, tempfile.TemporaryDirectory() as temp:
        output = folder / f"{mode}.wav"
        reference_wav = Path(temp) / "reference.wav"
        ffmpeg(*media(reference), "-map", "0:a:0", "-t", 30, "-ar", 24000, "-ac", 1,
               "-c:a", "pcm_s16le", reference_wav)
        args = [executable(interpreter), str(Path(__file__).with_name("neural_worker.py")),
                mode, str(reference_wav), str(output)]
        if mode == "clone":
            args.extend([language, str(exaggeration)])
        else:
            input_wav = Path(temp) / "input.wav"
            ffmpeg(*media(audio), "-map", "0:a:0", "-ar", 24000, "-ac", 1,
                   "-c:a", "pcm_s16le", input_wav)
            args.append(str(input_wav))
        run(args, speech=text, timeout=1800)
        if not output.is_file():
            raise ValueError("Chatterbox did not produce a WAV file.")
        return result(audio=output)
