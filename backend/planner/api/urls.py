from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import FuelPlanMapView, FuelPlanView, FuelStationViewSet, HealthView, NearestPlaceView

router = SimpleRouter()
router.register("fuel-stations", FuelStationViewSet, basename="fuel-station")

urlpatterns = [
    path("fuel-plans/", FuelPlanView.as_view(), name="fuel-plan"),
    path("fuel-plans/map/", FuelPlanMapView.as_view(), name="fuel-plan-map"),
    path("places/nearest/", NearestPlaceView.as_view(), name="nearest-place"),
    path("health/", HealthView.as_view(), name="health"),
    path("", include(router.urls)),
]
