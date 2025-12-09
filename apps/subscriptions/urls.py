from django.urls import path
from . import views

app_name = 'subscriptions'

urlpatterns = [
    # Admin URLs
    path('admin/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin/plans/', views.plan_list, name='plan_list'),
    path('admin/plans/create/', views.create_plan, name='create_plan'),
    path('admin/plans/data/', views.get_plans_data, name='get_plans_data'),
    path('admin/plans/edit/<int:plan_id>/', views.edit_plan, name='edit_plan'),
    path('admin/plans/delete/<int:plan_id>/', views.delete_plan, name='delete_plan'),

    # User subscription flow URLs
    path('plans/', views.PlanListView.as_view(), name='plan_list'),
    path('payment/step-1/', views.BillingInfoView.as_view(), name='payment_step_1'),
    path('payment/step-2/', views.PaymentInfoView.as_view(), name='payment_step_2'),
    path('payment/step-3/', views.ConfirmationView.as_view(), name='payment_step_3'),
]