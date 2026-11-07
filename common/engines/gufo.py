"""Gufo CLI translation; model names and optional artifacts come from profiles."""


def server_command(binary, directory, model, profile):
    command = [str(binary), "serve", "llm", "--model", str(directory / model["target"]),
               "--host", profile["host"], "--port", str(profile["port"]),
               "--served-model-name", model["id"], "--sessions", str(profile["sessions"]),
               "--context", str(profile["context"]), "--prefill-chunk", str(profile["prefill_chunk"]),
               "--cache-ram-bytes", str(profile["cache_ram_bytes"])]
    if profile.get("mtp"):
        if not model.get("mtp"):
            raise ValueError(f"Model {model['id']} has no configured MTP artifact")
        command += ["--speculative", "mtp", "--mtp-model", str(directory / model["mtp"]),
                    "--draft-tokens", str(profile["draft_tokens"])]
    else:
        command += ["--speculative", "off"]
    if profile.get("vision"):
        if not model.get("vision"):
            raise ValueError(f"Model {model['id']} has no configured vision artifact")
        command += ["--mmproj", str(directory / model["vision"])]
    return command
