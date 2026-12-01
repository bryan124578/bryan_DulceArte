from django.urls import include, path

urlpatterns = [
    path('api/', include('pasteleria.api_urls')),
    path('', include('pasteleria.urls')),
]
