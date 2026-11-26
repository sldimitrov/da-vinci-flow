from django.urls import path

from legal.api import views
from shared.api.routing import method_router

rule_set_patterns = [
    path('legal-rule-sets', views.RuleSetListApi.as_view(), name='legal-rule-sets'),
    path('legal-rule-sets/<uuid:rule_set_id>',
         method_router(get=views.RuleSetDetailApi, patch=views.RuleSetUpdateApi), name='legal-rule-set-detail'),
    path('legal-rule-sets/<uuid:rule_set_id>/new-version', views.RuleSetNewVersionApi.as_view(),
         name='legal-rule-set-new-version'),
    path('legal-rule-sets/<uuid:rule_set_id>/activate', views.RuleSetActivateApi.as_view(),
         name='legal-rule-set-activate'),
]

urlpatterns = [*rule_set_patterns]
