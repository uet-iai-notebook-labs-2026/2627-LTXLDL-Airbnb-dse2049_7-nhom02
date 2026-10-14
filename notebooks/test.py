import pandas as pd
import numpy as np
import yaml
from pathlib import Path

config_path = "configs/cape-town.yaml"
with open(config_path, 'r', encoding = 'utf-8') as f:
    config = yaml.safe_load(f)

print(config)