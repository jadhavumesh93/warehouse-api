from django.urls import path

from app import views

urlpatterns = [
    # Auth
    path("auth/login/", views.LoginView.as_view()),
    path("auth/refresh/", views.RefreshView.as_view()),
    path("auth/me/", views.MeView.as_view()),

    # Warehouse — specific routes before dynamic <int:pk>
    path("locations/", views.LocationsView.as_view()),
    path("pallets/check-number/", views.CheckNumberView.as_view()),
    path("pallets/load/", views.LoadPalletView.as_view()),
    path("pallets/<int:pk>/unload/", views.UnloadPalletView.as_view()),
    path("pallets/<int:pk>/", views.PalletDetailView.as_view()),

    # Shuttle
    path("shuttle/", views.ShuttleView.as_view()),

    # Dashboard
    path("dashboard/summary/", views.DashboardSummaryView.as_view()),
    path("dashboard/history/", views.DashboardHistoryView.as_view()),

    # User admin
    path("users/", views.UsersListCreateView.as_view()),
    path("users/<int:pk>/reset-password/", views.UserResetPasswordView.as_view()),
    path("users/<int:pk>/", views.UserDetailView.as_view()),
]