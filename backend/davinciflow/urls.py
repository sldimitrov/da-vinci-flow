"""
URL configuration for davinciflow project.

All API endpoints live under /api/v1 (spec 06 §5.1).
"""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('api/v1/', include('shared.api.urls')),
    path('api/v1/', include('core.api.urls')),
    path('api/v1/', include('courses.api.urls')),
    path('api/v1/', include('participants.api.urls')),
    path('api/v1/', include('trainers.api.urls')),
    path('api/v1/', include('legal.api.urls')),
    path('api/v1/', include('dashboard.api.urls')),
    path('api/v1/', include('audit.api.urls')),
]

# Local development only (ADR-0001 decision 9).
if settings.ADMIN_ENABLED:
    urlpatterns.append(path('admin/', admin.site.urls))
