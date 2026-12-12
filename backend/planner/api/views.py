from django.core import signing
from django.shortcuts import render
from django.urls import reverse
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ReadOnlyModelViewSet

from planner.models import FuelStation
from planner.services.errors import PlanningError
from planner.services.geocoding import from_coordinates
from planner.services.planner import PlanRequest, build_plan

from .permissions import HasAPIKey
from .schemas import (
    PLAN_EXAMPLES,
    ErrorSerializer,
    FuelPlanSerializer,
    HealthSerializer,
    NearestPlaceSerializer,
)
from .serializers import FuelStationSerializer, PlanRequestSerializer, PointSerializer

_MAP_SALT = "planner.map"
_MAP_LINK_SECONDS = 60 * 60 * 24


class FuelPlanView(APIView):
    permission_classes = [HasAPIKey]

    @extend_schema(
        summary="Plan fuel stops for a trip",
        description=(
            "Routes the trip, finds the fuel stations along it and chooses where to stop and "
            "how much to buy so the total cost is as low as possible while the vehicle (500-mile "
            "range, 10 MPG) never runs dry. Returns the route, each stop, and the total spend."
        ),
        request=PlanRequestSerializer,
        responses={
            200: FuelPlanSerializer,
            400: ErrorSerializer,
            401: ErrorSerializer,
            422: ErrorSerializer,
            429: ErrorSerializer,
            503: ErrorSerializer,
        },
        examples=PLAN_EXAMPLES,
    )
    def post(self, request):
        serializer = PlanRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan_request = PlanRequest(**serializer.validated_data)
        plan = build_plan(plan_request)
        # A signed link lets a browser open the map without the API key.
        token = signing.dumps(plan_request.as_dict(), salt=_MAP_SALT, compress=True)
        plan["map_url"] = request.build_absolute_uri(f"{reverse('fuel-plan-map')}?t={token}")
        return Response(plan)


class FuelPlanMapView(APIView):
    """Server-rendered interactive map for a signed plan link."""

    @extend_schema(exclude=True)
    def get(self, request):
        try:
            data = signing.loads(
                request.query_params.get("t", ""), salt=_MAP_SALT, max_age=_MAP_LINK_SECONDS
            )
        except signing.BadSignature:
            raise InvalidMapLink("This map link is invalid or has expired.") from None
        return render(request, "planner/map.html", {"plan": build_plan(PlanRequest(**data))})


class NearestPlaceView(APIView):
    permission_classes = [HasAPIKey]

    @extend_schema(
        summary="Name a point picked on a map",
        description="Answered offline from ZIP-code data, so it makes no external call.",
        parameters=[PointSerializer],
        responses={200: NearestPlaceSerializer, 400: ErrorSerializer, 422: ErrorSerializer},
    )
    def get(self, request):
        serializer = PointSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        place = from_coordinates(**serializer.validated_data)
        return Response({"label": place.label, "latitude": place.lat, "longitude": place.lon})


class InvalidMapLink(PlanningError):
    status = 400
    code = "validation_error"


@extend_schema_view(
    retrieve=extend_schema(
        summary="One station", responses={200: FuelStationSerializer, 404: ErrorSerializer}
    ),
    list=extend_schema(
        summary="List stations",
        parameters=[
            OpenApiParameter("state", str, description="Two-letter state code"),
            OpenApiParameter("search", str, description="Part of a name or city"),
            OpenApiParameter("ordering", str, enum=["price", "-price"]),
        ]
    )
)
class FuelStationViewSet(ReadOnlyModelViewSet):
    serializer_class = FuelStationSerializer
    permission_classes = [HasAPIKey]

    def get_queryset(self):
        queryset = FuelStation.objects.all()
        params = self.request.query_params
        if state := params.get("state"):
            queryset = queryset.filter(state=state.upper())
        if term := params.get("search"):
            queryset = queryset.filter(name__icontains=term) | queryset.filter(
                city__icontains=term
            )
        if (ordering := params.get("ordering")) in {"price", "-price"}:
            queryset = queryset.order_by(ordering, "id")
        return queryset


class HealthView(APIView):
    throttle_classes = []

    @extend_schema(
        summary="Health check",
        responses={200: HealthSerializer, 503: HealthSerializer},
        auth=[],
    )
    def get(self, request):
        count = FuelStation.objects.count()
        return Response(
            {"status": "ok" if count else "no_data", "stations": count},
            status=200 if count else 503,
        )
