import os
import yaml
from app.config.models import PoolConfig

DEFAULT_CONFIG_PATH = "config/priority-config.yaml"


def load_config(path: str = None) -> PoolConfig:
    config_path = path or os.environ.get("CONFIG_PATH", DEFAULT_CONFIG_PATH)
    with open(config_path, "r") as f:
        raw = yaml.safe_load(f)

    pool_data = raw.get("pool", raw)
    # Rename priority-tree key to priority_tree for Pydantic
    if "priority-tree" in pool_data:
        pool_data["priority_tree"] = pool_data.pop("priority-tree")

    return PoolConfig(**pool_data)
