"""
URL configuration for davinciflow project.

All API endpoints live under /api/v1 (spec 06 §5.1).
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/', include('shared.api.urls')),
]
