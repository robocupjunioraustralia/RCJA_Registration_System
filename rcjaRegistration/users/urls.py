from django.urls import path

from . import views
app_name = 'users'
urlpatterns = [
    path('accounts/profile',views.details, name="details"),
    path('accounts/signup', views.signup, name="signup"),
    path('accounts/verify', views.verifyLogin, name="verifyLogin"),
    path('accounts/email/change', views.changeEmail, name="changeEmail"),
    path('accounts/email/confirm', views.confirmEmailChange, name="confirmEmailChange"),
    path('termsAndConditions', views.termsAndConditions, name="termsAndConditions"),
    path('user/setCurrentAdminCountry/<int:countryID>', views.setCurrentAdminCountry, name='setCurrentAdminCountry'),
    path('user/setCurrentAdminYear/<int:year>', views.setCurrentAdminYear, name='setCurrentAdminYear'),
    path('user/setCurrentAdminState/<int:stateID>', views.setCurrentAdminState, name='setCurrentAdminState'),
    path('user/adminChangelog/', views.adminChangelog, name='adminChangelog'),
]
