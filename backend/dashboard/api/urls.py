from django.urls import path

from dashboard.api import views

home_patterns = [
    path('home/action-queues', views.ActionQueuesApi.as_view(), name='home-action-queues'),
]

urlpatterns = [
    *home_patterns,
]
