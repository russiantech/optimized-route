"""Domain errors. Each carries the HTTP status and stable code the API returns."""


class PlanningError(Exception):
    status = 422
    code = "planning_error"

    def __init__(self, message: str, **details):
        super().__init__(message)
        self.message = message
        self.details = details


class LocationNotFound(PlanningError):
    code = "location_not_found"


class OutsideUSA(PlanningError):
    code = "outside_usa"


class NoRoute(PlanningError):
    code = "no_route"


class NoFeasiblePlan(PlanningError):
    code = "no_feasible_fuel_plan"


class DataUnavailable(PlanningError):
    status = 503
    code = "data_unavailable"


class UpstreamUnavailable(PlanningError):
    status = 503
    code = "routing_unavailable"
