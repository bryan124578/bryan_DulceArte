from django.contrib import admin
from django.urls import path, include
from pasteleria.views import LoginPorRolView

urlpatterns = [
    path('admin/', admin.site.urls),

    path('accounts/login/', LoginPorRolView.as_view(), name='login'),
    path('accounts/', include('django.contrib.auth.urls')),
    path('api/', include('pasteleria.api_urls')),
    path('', include('pasteleria.urls')),
    ]