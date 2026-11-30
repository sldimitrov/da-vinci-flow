"""The standard list envelope (spec 06 §6.1, §7).

    {"items": [...], "page": 1, "page_size": 50, "total": 124, "has_next": true}

?page= is 1-based; ?page_size= defaults to 50, at most 200 (PAGE-01/02).
"""
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer


class StandardPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 200

    def get_paginated_response(self, data):
        return Response({
            'items': data,
            'page': self.page.number,
            'page_size': self.get_page_size(self.request),
            'total': self.page.paginator.count,
            'has_next': self.page.has_next(),
        })

    def get_paginated_response_schema(self, schema):
        return {
            'type': 'object',
            'required': ['items', 'page', 'page_size', 'total', 'has_next'],
            'properties': {
                'items': schema,
                'page': {'type': 'integer'},
                'page_size': {'type': 'integer'},
                'total': {'type': 'integer'},
                'has_next': {'type': 'boolean'},
            },
        }


def get_paginated_response(*, serializer_class: type[BaseSerializer], queryset, request, view,
                           pagination_class=StandardPagination) -> Response:
    """One page of `queryset` in the standard envelope (HackSoft styleguide, List APIs)."""
    paginator = pagination_class()
    page = paginator.paginate_queryset(queryset, request, view=view)
    return paginator.get_paginated_response(serializer_class(page, many=True).data)
