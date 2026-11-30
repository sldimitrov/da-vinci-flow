from django.urls import path

from core.api.company_views import CompanyDetailApi, CompanyUpdateApi
from core.api.views import LoginView, LogoutView, MeView
from shared.api.routing import method_router

urlpatterns = [
    path('auth/login', LoginView.as_view(), name='auth-login'),
    path('auth/logout', LogoutView.as_view(), name='auth-logout'),
    path('auth/me', MeView.as_view(), name='auth-me'),
    path('company', method_router(get=CompanyDetailApi, patch=CompanyUpdateApi), name='company'),
]
