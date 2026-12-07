"""
Temporary settings for generating foundational migrations.
Never use these settings to apply migrations.
"""

from .postgres_migration_settings import *

MIGRATION_MODULES = {
    **MIGRATION_MODULES,
    "moderation": None,
}