"""Render portable OpenCode 2 overrides for a managed T3 instance."""

import json
from pathlib import Path
import sys


HYBRID_PROFILE = "opencode-openai-deepseek"
HYBRID_RULES = f"profiles/{HYBRID_PROFILE}/delegation.md"


def render(config):
    agents = {}
    hybrid_rules = [
        path for path in config.get("instructions", []) if path.endswith("/" + HYBRID_RULES)
    ]
    local_models = {}
    for entry in [config, *config["agent"].values()]:
        provider, _, model_id = entry.get("model", "").partition("/")
        if provider == "omlx" and model_id:
            efforts = local_models.setdefault(model_id, set())
            if entry.get("variant"):
                efforts.add(entry["variant"])

    for name, entry in config["agent"].items():
        if "model" not in entry:
            continue
        model = entry["model"]
        if entry.get("variant"):
            model += "#" + entry["variant"]
        agents[name] = {"model": model}
        if hybrid_rules and name in {"worker", "worker-complex"} and "description" in entry:
            agents[name]["description"] = entry["description"]

    result = {"model": config["model"], "agents": agents}
    if hybrid_rules:
        result["instructions"] = hybrid_rules
    if local_models:
        # OpenCode 2 requires an array. A map silently drops the entire provider.
        result["providers"] = {
            "omlx": {
                "name": "oMLX",
                "package": "@opencode/ai/providers/openai-compatible",
                "settings": {
                    "baseURL": "http://127.0.0.1:8000/v1",
                    "apiKey": "{file:~/.local/state/agent-orchestration/omlx-key}",
                },
                "models": {
                    model_id: {
                        "name": model_id,
                        "variants": [
                            {"id": effort, "body": {"reasoning_effort": effort}}
                            for effort in sorted(efforts)
                        ],
                    }
                    for model_id, efforts in local_models.items()
                },
            }
        }
    return result


if __name__ == "__main__":
    print(json.dumps(render(json.loads(Path(sys.argv[1]).read_text())), indent=2))
