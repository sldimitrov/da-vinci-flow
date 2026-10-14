from django.urls import path

from shared.api.routing import method_router
from trainers.api import views

# Spec 08 paths have no trailing slash, so the group lists full paths instead of include('trainers/').
trainer_patterns = [
    path('trainers', method_router(get=views.TrainerListApi, post=views.TrainerCreateApi), name='trainers'),
    path('trainers/<uuid:trainer_id>', method_router(get=views.TrainerDetailApi, patch=views.TrainerUpdateApi),
         name='trainer-detail'),
]

urlpatterns = [
    *trainer_patterns,
]
