from drf_yasg.generators import OpenAPISchemaGenerator
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

class CustomSchemaGenerator(OpenAPISchemaGenerator):
    def get_schema(self, request=None, public=False):
        schema = super().get_schema(request, public)
        # Exclude Wagtail admin API endpoints from schema
        excluded_paths = [
            '/api/v2/documents/',
            '/api/v2/images/',
            '/api/v2/pages/',
        ]
        schema['paths'] = {
            path: path_item
            for path, path_item in schema['paths'].items()
            if not any(path.startswith(excluded) for excluded in excluded_paths)
        }
        return schema

    def get_serializer(self, view):
        # Short-circuit schema generation for views that may fail
        if getattr(view, 'swagger_fake_view', False):
            return None
        try:
            return view.get_serializer()
        except Exception:
            return None

schema_view = get_schema_view(
    openapi.Info(
        title="Hotel API",
        default_version='v1',
        description="API for hotel search and room types",
    ),
    public=True,
    generator_class=CustomSchemaGenerator,
)