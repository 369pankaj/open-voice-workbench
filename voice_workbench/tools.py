"""Shared tool definitions for MCP and the command line."""

import math

from . import audio


def string(description, limit=4096):
    return {"type": "string", "description": description, "minLength": 1, "maxLength": limit}


def number(description, minimum, maximum, default=None, *, integer=False):
    schema = {"type": "integer" if integer else "number", "description": description,
              "minimum": minimum, "maximum": maximum}
    if default is not None:
        schema["default"] = default
    return schema


def obj(properties, required=()):
    return {"type": "object", "properties": properties, "required": list(required),
            "additionalProperties": False}


VOICE = {**string("eSpeak language or variant, for example en-us, hi or en+f2.", 80),
         "default": "en-us"}
SPEECH_CONTROLS = {
    "voice": VOICE,
    "rate": number("Words per minute.", 80, 450, 165, integer=True),
    "pitch": number("Voice pitch.", 0, 99, 50, integer=True),
}
FILE = string("Path to a local audio or video file.")
REFERENCE = string("Path to a local recording of the target voice.")
AUTHORIZED = {"type": "boolean", "description": "True when the reference speaker authorized this use."}
CUE = obj({
    "start_ms": number("Cue start in milliseconds.", 0, 3_600_000, integer=True),
    "end_ms": number("Cue end in milliseconds.", 1, 3_600_000, integer=True),
    "text": string("Translated or replacement spoken text.", 1000),
    "voice": VOICE,
}, ("start_ms", "end_ms", "text"))


TOOLS = {
    "audio_status": ("Show local engine configuration and the output folder.",
                     obj({}), audio.settings),
    "list_voices": ("List installed eSpeak languages and voices.", obj({}), audio.list_voices),
    "text_to_speech": ("Render speech locally with an eSpeak language, speaking rate and pitch.",
                       obj({
                           "text": string("Text to speak.", 12000),
                           **SPEECH_CONTROLS,
                       }, ("text",)), audio.speak),
    "neural_text_to_speech": ("Render English or Bengali neural speech offline.",
                              obj({
                                  "text": string("Text to speak. For bn_ voices, use Bengali script and spell out numbers.", 4000),
                                  "voice": {"type": "string", "enum": [*audio.KOKORO_VOICES, *audio.BENGALI_VOICES],
                                            "description": "Choose a Kokoro voice for English or bn_narrator, bn_storyteller, or bn_orb for Bengali.",
                                            "default": "am_michael"},
                                  "speed": number("Speech speed multiplier. Omit to use the selected voice's default.", 0.5, 2),
                              }, ("text",)), audio.neural_speech),
    "preview_voices": ("Compare up to five voice, rate and pitch profiles using the same line.",
                       obj({
                           "text": string("Sample line for the preview.", 1000),
                           "profiles": {"type": "array", "items": obj(SPEECH_CONTROLS),
                                        "minItems": 1, "maxItems": 5},
                       }, ("text", "profiles")), audio.preview_voices),
    "voice_clone": ("Use Chatterbox to synthesize speech in the voice of a reference speaker.",
                    obj({
                        "text": string("Text to speak in the reference voice.", 300),
                        "reference": REFERENCE,
                        "authorized": AUTHORIZED,
                        "language": {**string("Chatterbox language code.", 8), "default": "en"},
                        "exaggeration": number("Expression strength.", 0.25, 2, 0.5),
                    }, ("text", "reference", "authorized")),
                    lambda **args: audio.neural("clone", **args)),
    "voice_convert": ("Use Chatterbox to convert recorded speech into the reference voice.",
                      obj({"audio": FILE, "reference": REFERENCE, "authorized": AUTHORIZED},
                          ("audio", "reference", "authorized")),
                      lambda **args: audio.neural("convert", **args)),
    "transcribe_audio": ("Create text and SRT subtitles with a local whisper.cpp model.",
                         obj({"audio": FILE,
                              "language": {**string("Language code or auto.", 8), "default": "auto"}},
                             ("audio",)), audio.transcribe),
    "clean_audio": ("Reduce steady noise and low-frequency rumble with FFmpeg.",
                    obj({"audio": FILE, "reduction_db": number("Target noise reduction in dB.", 0.01, 40, 12)},
                        ("audio",)), audio.clean_audio),
    "sound_effect": ("Synthesize a rain, wind, rumble, chime or alarm WAV.",
                     obj({
                         "preset": {"type": "string", "enum": list(audio.EFFECTS)},
                         "seconds": number("Audio length in seconds.", 0.25, 60, 3),
                         "seed": number("Seed for noise effects.", 0, 2**31 - 1, 42, integer=True),
                     }, ("preset",)), audio.sound_effect),
    "dub_audio": ("Render a timed replacement dialogue track from a supplied script, with an optional background stem.",
                  obj({
                      "segments": {"type": "array", "items": CUE, "minItems": 1, "maxItems": 150},
                      "voice": VOICE,
                      "background": string("Optional separate background music/effects track."),
                  }, ("segments",)), audio.dub),
}


def validate(schema, value, path="arguments"):
    kind = schema["type"]
    valid = {
        "object": type(value) is dict,
        "array": type(value) is list,
        "string": type(value) is str,
        "boolean": type(value) is bool,
        "integer": type(value) is int,
        "number": type(value) is int or (type(value) is float and math.isfinite(value)),
    }
    if not valid[kind]:
        raise ValueError(f"{path} must be of type {kind}.")
    if kind == "object":
        properties = schema["properties"]
        for key in schema["required"]:
            if key not in value:
                raise ValueError(f"Missing {path}.{key}.")
        for key, item in value.items():
            if key not in properties:
                raise ValueError(f"Unknown field {path}.{key}.")
            validate(properties[key], item, f"{path}.{key}")
    elif kind == "array":
        if not schema["minItems"] <= len(value) <= schema["maxItems"]:
            raise ValueError(f"{path} must contain {schema['minItems']} to {schema['maxItems']} items.")
        for index, item in enumerate(value):
            validate(schema["items"], item, f"{path}[{index}]")
    elif kind == "string":
        if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 4096) or "\0" in value:
            raise ValueError(f"{path} has an invalid length or contains a null byte.")
        if "enum" in schema and value not in schema["enum"]:
            raise ValueError(f"{path} must be one of {', '.join(schema['enum'])}.")
    elif kind in {"integer", "number"} and not schema["minimum"] <= value <= schema["maximum"]:
        raise ValueError(f"{path} must be in the range {schema['minimum']} to {schema['maximum']}.")


def describe():
    return [{"name": name, "description": text, "inputSchema": schema}
            for name, (text, schema, _) in TOOLS.items()]


def call(name, arguments):
    if not isinstance(name, str) or name not in TOOLS:
        raise ValueError(f"Unknown tool: {name}")
    _, schema, handler = TOOLS[name]
    validate(schema, arguments)
    return handler(**arguments)
