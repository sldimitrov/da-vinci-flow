from django.urls import path

from audit.api import views

audit_event_patterns = [
    path('audit-events', views.AuditEventListApi.as_view(), name='audit-events'),
]

urlpatterns = [*audit_event_patterns]
