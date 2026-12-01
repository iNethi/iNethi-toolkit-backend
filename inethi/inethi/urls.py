"""
URL configuration for app project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
)

#Dirk add statics (This is to display the API nicely in the browser - CSS +JS)
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/schema/', SpectacularAPIView.as_view(), name='api-schema'),
    path('api/v1/docs/',
         SpectacularSwaggerView.as_view(url_name='api-schema'),
         name='api-docs'),
    path('api/v1/user/', include('user.urls')),
    #Dirk Remove to complete testing
    #path('api/v1/', include('wallet.urls', namespace='wallet')),
    path('api/v1/', include(
        'smart_contracts.urls', namespace='smart_contracts'
    )),
    path('api/v1/', include(
        'services.urls', namespace='services'
    )),
    path('api/v1/', include(
        'transaction.urls', namespace='transaction'
    )),
    path('api/v1/', include('radiusdesk.urls', namespace='radiusdesk')),
    path('api/v1/', include('network.urls', namespace='network')),
    path('api/v1/', include('reward.urls', namespace='reward')),
    path('api/v1/', include('ocs.urls', namespace='ocs')),
    path('api/v1/', include('payment_yoco.urls', namespace='yoco')),
    path('api/v1/', include('payment_paystack.urls', namespace='paystack')),
    path('api/v1/', include('payment_mpesa.urls', namespace='mpesa')),
    path("mpesa/",  include("daraja_sdk.urls", namespace="daraja_sdk")),

]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

if not settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
