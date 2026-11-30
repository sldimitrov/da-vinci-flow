"""One API class per operation on REST paths (docs/guides/django-styleguide.md, URLs).

The styleguide gives each API its own URL (`/trainers/create/`). Spec 08 instead
uses REST paths where several operations share one URL (`GET` and `POST /trainers`).
method_router() keeps one class per operation and sends each HTTP method to its class:

    path('trainers', method_router(get=TrainerListApi, post=TrainerCreateApi), name='trainers')

Each API keeps its own permissions, serializers and @extend_schema; the OpenAPI
generator reads them through the router's method attributes.
"""
from rest_framework.views import APIView


def method_router(**apis: type[APIView]):
    handlers = {method.upper(): api.as_view() for method, api in apis.items()}

    class MethodRouter(APIView):
        # The OpenAPI generator decides on the list envelope from the view's pagination_class.
        pagination_class = getattr(apis.get('get'), 'pagination_class', None)

        def dispatch(self, request, *args, **kwargs):
            handler = handlers.get(request.method)
            if handler is None:
                return super().dispatch(request, *args, **kwargs)  # DRF's 405 in the shared error format
            return handler(request, *args, **kwargs)

    for method, api in apis.items():
        # Exposes the methods (and their @extend_schema) to OpenAPI and to DRF's 405/OPTIONS handling.
        setattr(MethodRouter, method.lower(), getattr(api, method.lower()))
    MethodRouter.__name__ = MethodRouter.__qualname__ = 'Router(' + ', '.join(a.__name__ for a in apis.values()) + ')'
    return MethodRouter.as_view()
