from django.urls import path
from . import views

app_name = 'paystack'

urlpatterns = [
    # Status and configuration
    path('paystack/status/', views.paystack_status, name='paystack-status'),
    
    # Checkout operations
    path('paystack/checkout/', views.create_checkout, name='paystack-checkout'),
    path('paystack/verify/<str:reference>/', views.verify_transaction, name='paystack-verify'),
    path('paystack/details/<int:pk>/', views.paystack_details, name='paystack-details'),
    
    # Recurring/saved card operations
    path('paystack/charge-saved/', views.charge_saved_card, name='paystack-charge-saved'),
    path('paystack/deactivate-card/', views.deactivate_card, name='paystack-deactivate-card'),
    
    # Refunds
    path('paystack/refund/', views.refund_transaction, name='paystack-refund'),
    
    # Webhook (no slash variant for compatibility)
    path('paystack/webhook/', views.webhook, name='paystack-webhook'),
    path('paystack/webhook', views.webhook, name='paystack-webhook-noslash'),
]
