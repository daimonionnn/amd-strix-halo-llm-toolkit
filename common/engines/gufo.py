"""Gufo CLI translation; model names and optional artifacts come from profiles.

Gufo v0.32.0 deprecated --prefill-chunk (prompts beside decoders are split by
layers) and v0.34.0 deprecated --draft-tokens (each model sets its own draft
width). Newer releases accept both and ignore them with a warning, so they are
passed only to runtimes marked ``legacy_cli`` (the v0.31.0 builds), where
--prefill-chunk still changes scheduling: its v0.31.0 default is 512.
"""


def server_command(binary, directory, model, profile):
    command = [str(binary), "serve", "llm", "--model", str(directory / model["target"]),
               "--host", profile["host"], "--port", str(profile["port"]),
               "--served-model-name", model["id"], "--sessions", str(profile["sessions"]),
               "--context", str(profile["context"])]
    legacy = profile.get("legacy_cli", False)
    if legacy and "prefill_chunk" in profile:
        command += ["--prefill-chunk", str(profile["prefill_chunk"])]
    command += ["--cache-ram-bytes", str(profile["cache_ram_bytes"])]
    if profile["context"] > 262144:
        command += ["--enable-yarn"]
    if profile.get("mtp"):
        if not model.get("mtp"):
            raise ValueError(f"Model {model['id']} has no configured MTP artifact")
        command += ["--speculative", "mtp", "--mtp-model", str(directory / model["mtp"])]
        if legacy and "draft_tokens" in profile:
            command += ["--draft-tokens", str(profile["draft_tokens"])]
    else:
        command += ["--speculative", "off"]
    if profile.get("vision"):
        if not model.get("vision"):
            raise ValueError(f"Model {model['id']} has no configured vision artifact")
        command += ["--mmproj", str(directory / model["vision"])]
    return command
