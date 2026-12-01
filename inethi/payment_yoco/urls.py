from django.urls import path
from . import views

app_name = 'yoco' # <--- Dit moet pas by jou namespace

urlpatterns = [
    path('yoco/hello/', views.hello_world_yoco, name='yoco-hello'),
    path('yoco/checkout/', views.create_yoco_checkout, name='yoco-checkout'),
#    path('yoco/webhook/', views.yoco_webhook, name='yoco-webhook'),
    path("yoco/webhook", views.yoco_webhook, name="yoco-webhook-noslash"),
    path('yoco/details/<int:pk>/', views.yoco_details, name='yoco-details'),
]
