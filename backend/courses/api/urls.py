from django.urls import path

from courses.api import views

urlpatterns = [
    path('courses', views.CourseListCreateView.as_view(), name='courses'),
    path('courses/<uuid:course_id>', views.CourseDetailView.as_view(), name='course-detail'),
    path('courses/<uuid:course_id>/open', views.CourseOpenView.as_view(), name='course-open'),
    path('courses/<uuid:course_id>/start', views.CourseStartView.as_view(), name='course-start'),
    path('courses/<uuid:course_id>/complete', views.CourseCompleteView.as_view(), name='course-complete'),
    path('courses/<uuid:course_id>/cancel', views.CourseCancelView.as_view(), name='course-cancel'),
    path('courses/<uuid:course_id>/archive', views.CourseArchiveView.as_view(), name='course-archive'),
]
