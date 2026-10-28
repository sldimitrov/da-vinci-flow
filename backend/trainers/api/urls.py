from django.urls import path

from shared.api.routing import method_router
from trainers.api import assignment_views, declaration_views, views

# Spec 08 paths have no trailing slash, so each group lists full paths instead of include('trainers/').
trainer_patterns = [
    path('trainers', method_router(get=views.TrainerListApi, post=views.TrainerCreateApi), name='trainers'),
    path('trainers/<uuid:trainer_id>', method_router(get=views.TrainerDetailApi, patch=views.TrainerUpdateApi),
         name='trainer-detail'),
]

assignment_patterns = [
    path('trainer-assignments',
         method_router(get=assignment_views.TrainerAssignmentListApi, post=assignment_views.TrainerAssignmentCreateApi),
         name='trainer-assignments'),
    path('trainer-assignments/<uuid:assignment_id>', assignment_views.TrainerAssignmentDetailApi.as_view(),
         name='trainer-assignment-detail'),
    path('trainer-assignments/<uuid:assignment_id>/contracts',
         assignment_views.TrainerAssignmentContractPrepareApi.as_view(), name='trainer-assignment-contracts'),
    path('trainer-assignments/<uuid:assignment_id>/activate', assignment_views.TrainerAssignmentActivateApi.as_view(),
         name='trainer-assignment-activate'),
    path('trainer-assignments/<uuid:assignment_id>/complete', assignment_views.TrainerAssignmentCompleteApi.as_view(),
         name='trainer-assignment-complete'),
    path('trainer-assignments/<uuid:assignment_id>/cancel', assignment_views.TrainerAssignmentCancelApi.as_view(),
         name='trainer-assignment-cancel'),
    path('trainer-assignments/<uuid:assignment_id>/insurance-declarations',
         declaration_views.DeclarationCreateApi.as_view(), name='trainer-assignment-declarations'),
]

declaration_patterns = [
    path('insurance-declarations/<uuid:declaration_id>', declaration_views.DeclarationUpdateApi.as_view(),
         name='insurance-declaration-detail'),
    path('insurance-declarations/<uuid:declaration_id>/confirm', declaration_views.DeclarationConfirmApi.as_view(),
         name='insurance-declaration-confirm'),
    path('insurance-declarations/<uuid:declaration_id>/document', declaration_views.DeclarationDocumentApi.as_view(),
         name='insurance-declaration-document'),
]

contract_patterns = [
    path('contracts/<uuid:contract_id>/sign', assignment_views.ContractSignApi.as_view(), name='contract-sign'),
    path('contracts/<uuid:contract_id>/document', assignment_views.ContractDocumentApi.as_view(),
         name='contract-document'),
]

urlpatterns = [
    *trainer_patterns,
    *assignment_patterns,
    *contract_patterns,
    *declaration_patterns,
]
