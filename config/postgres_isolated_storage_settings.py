from .postgres_isolated_runtime_settings import *
from pathlib import Path
import os
MEDIA_ROOT = Path(os.environ['LOCALAPPDATA']) / 'InternDN' / 'phase7-isolated-media-5433'
