import json
import os
from jsonschema import validate, ValidationError

CONFIG_SCHEMA = {
    "type": "object",
    "properties": {
        "symbols": {"type": "array"},
        "days_back": {"type": "number"},
        "timeframes": {"type": "array"},
    },
    "required": ["symbols"]
}


def load_config(path: str = None) -> dict:
    """Load JSON config from path or default config/config.json"""
    if path is None:
        # Default to <project_root>/config/config.json where project_root is two levels above src
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        path = os.path.join(project_root, "config", "config.json")
    with open(path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    try:
        validate(cfg, CONFIG_SCHEMA)
    except ValidationError as e:
        raise
    return cfg
