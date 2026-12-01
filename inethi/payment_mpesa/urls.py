from django.urls import path
from . import views

app_name = 'mpesa' 

urlpatterns = [
    path('mpesa/hello/', views.hello_world_mpesa, name='mpesa-hello'),
    path('mpesa/callback/', views.mpesa_callback, name='mpesa-callback'),
    path('mpesa/create-stk-push/', views.create_stk_push, name='mpesa-create-stk-push'),
#    path('mpesa/checkout/', views.create_mpesa_checkout, name='mpesa-checkout'),
#    path('mpesa/webhook/', views.mpesa_webhook, name='yoco-webhook'),
#    path("mpesa/webhook", views.mpesa_webhook, name="yoco-webhook-noslash"),
#    path('mpesa/details/<int:pk>/', views.mpesa_details, name='yoco-details'),
]
