"""URLconf with the admin routed, whatever ADMIN_ENABLED was at startup (CI runs without it)."""
from django.contrib import admin
from django.urls import path

urlpatterns = [path('admin/', admin.site.urls)]
