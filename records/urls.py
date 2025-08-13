from django.urls import path
from . import views

urlpatterns = [
    path('', views.login_view, name='login'),
    path('verify-2fa/', views.verify_2fa_view, name='verify_2fa'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('logout/', views.logout_view, name='logout'),
    path('record/<str:record_id>/', views.medical_record_detail, name='medical_record_detail'),
    path('create-record/', views.create_medical_record, name='create_medical_record'),
    path('create-prescription/', views.create_prescription, name='create_prescription'),
    path('patients/', views.patient_list, name='patient_list'),
    path('setup-2fa/', views.setup_2fa, name='setup_2fa'),
    path('confirm-2fa/', views.confirm_2fa, name='confirm_2fa'),
]
