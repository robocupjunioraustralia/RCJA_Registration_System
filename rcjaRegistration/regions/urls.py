from django.urls import path

from .moveStateCountry import adminMoveStateCountry

app_name = 'regions'
urlpatterns = [
    path('regions/admin/moveStateCountry/<int:stateID>', adminMoveStateCountry, name='adminMoveStateCountry'),
]
