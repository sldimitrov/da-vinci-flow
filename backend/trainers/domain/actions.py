"""What a user may do with a trainer, for the UI's buttons (spec 12 §2.1)."""
from core.rbac import Perm
from trainers.domain.choices import TrainerStatus


def trainer_allowed_actions(*, status: str, permission_codes: set[str]) -> list[str]:
    if Perm.TRAINER_WRITE in permission_codes and status != TrainerStatus.ARCHIVED:
        return ['update']
    return []
