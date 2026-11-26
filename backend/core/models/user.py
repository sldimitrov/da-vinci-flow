import uuid

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone

from core.managers import UserManager, normalize_email
from core.models.company import Company


class UserStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    LOCKED = 'LOCKED', 'Locked'
    DISABLED = 'DISABLED', 'Disabled'


class User(AbstractBaseUser):
    """Internal staff user (spec 07 §4.2).

    Custom model on purpose: UUID id, login by email, one company per user,
    status and lockout fields, and our own roles/permissions instead of
    Django's groups (so no PermissionsMixin).
    """

    Status = UserStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name='users')
    email = models.EmailField(max_length=254)
    full_name = models.CharField(max_length=255)
    # Subject from a future single sign-on provider (OIDC); unused for now.
    auth_subject = models.CharField(max_length=255, null=True, blank=True)
    # `password` and `last_login` come from AbstractBaseUser.
    password_changed_at = models.DateTimeField(null=True, blank=True)
    failed_attempts = models.IntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    # Sessions started before this moment are no longer valid ("sign out everywhere").
    session_valid_after = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=32, choices=UserStatus.choices, default=UserStatus.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    # Set on change only, so it stays empty until the first update.
    updated_at = models.DateTimeField(null=True, blank=True)
    lock_version = models.IntegerField(default=1)
    roles = models.ManyToManyField('core.Role', through='core.UserRole', related_name='users', blank=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    EMAIL_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        db_table = 'users'
        constraints = [
            # Unique across the system (ADR-0001 decision 8). Emails are stored
            # lowercase, which the check below enforces, so this is effectively
            # case-insensitive.
            models.UniqueConstraint(fields=['email'], name='uq_users__email'),
            models.CheckConstraint(condition=Q(email=Lower(F('email'))), name='ck_users__email_lowercase'),
            models.CheckConstraint(
                condition=Q(status__in=UserStatus.values),
                name='ck_users__status_valid',
            ),
            models.CheckConstraint(condition=Q(failed_attempts__gte=0), name='ck_users__failed_attempts_non_negative'),
        ]
        indexes = [
            models.Index(fields=['company', 'status'], name='ix_users__company_status'),
        ]

    def __str__(self):
        return self.email

    def clean(self):
        super().clean()
        self.email = normalize_email(self.email)

    def save(self, *args, **kwargs):
        # Normalize here too, so code that skips clean() (services, admin,
        # shell) can't store a mixed-case email.
        self.email = normalize_email(self.email)
        if not self._state.adding:
            self.updated_at = timezone.now()
        super().save(*args, **kwargs)

    def set_password(self, raw_password):
        super().set_password(raw_password)
        self.password_changed_at = timezone.now()

    @property
    def is_active(self):
        # Django's login refuses inactive users; only ACTIVE users may sign in.
        return self.status == UserStatus.ACTIVE

    # Django admin needs these three. Admin is routed only when ADMIN_ENABLED
    # (local development, or a server that opted in: ADR-0005); otherwise they
    # are False, so even a mistakenly routed admin would refuse everyone.
    # Even then only users with USER_ADMIN (the ADMIN role) get in: the admin
    # bypasses service commands and audit, so ordinary users must not reach it.
    @property
    def is_staff(self):
        if not (settings.ADMIN_ENABLED and self.is_active):
            return False
        # Imported here: core.selectors imports core.models.
        from core.rbac import Perm
        from core.selectors.rbac import get_permission_codes

        return Perm.USER_ADMIN in get_permission_codes(self)

    def has_perm(self, perm, obj=None):
        return self.is_staff

    def has_module_perms(self, app_label):
        return self.is_staff
