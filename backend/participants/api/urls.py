from django.urls import path

from participants.api import views

urlpatterns = [
    path('participants', views.ParticipantListCreateView.as_view(), name='participants'),
    path('participants/<uuid:participant_id>', views.ParticipantDetailView.as_view(), name='participant-detail'),
    path('payers', views.PayerListCreateView.as_view(), name='payers'),
    path('payers/<uuid:payer_id>', views.PayerDetailView.as_view(), name='payer-detail'),
    path('enrollments', views.EnrollmentListCreateView.as_view(), name='enrollments'),
    path('enrollments/<uuid:enrollment_id>', views.EnrollmentDetailView.as_view(), name='enrollment-detail'),
    path('enrollments/<uuid:enrollment_id>/price', views.EnrollmentPriceView.as_view(), name='enrollment-price'),
    path('enrollments/<uuid:enrollment_id>/payment-plan', views.EnrollmentPaymentPlanView.as_view(),
         name='enrollment-payment-plan'),
    path('enrollments/<uuid:enrollment_id>/activate', views.EnrollmentActivateView.as_view(),
         name='enrollment-activate'),
]
