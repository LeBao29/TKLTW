"""Four specialist groups; provisioning is idempotent and explicit."""
from . import rbac

SPECIALIST_GROUPS = rbac.DEFAULT_GROUPS


def seed_specialist_groups(*, reset=False):
    return rbac.seed_default_groups(reset=reset)
