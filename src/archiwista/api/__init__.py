"""HTTP API ``/api/v1`` (SPEC 9): thin routers over the application services."""

API_PREFIX = "/api/v1"
# The page's own routes, outside the API and its document (Nogat DEV-15.22).
PAGE_PREFIX = "/api"
# The OpenAPI document: English whatever the request's language (AGI-9.2).
OPENAPI_PATH = f"{API_PREFIX}/openapi.json"
# The kit's API page (Nogat AGI-6.12): static files without data, served
# without a session.
DOCS_PATH = f"{API_PREFIX}/docs"
# The former Swagger UI page: a redirect to the API page now.
FORMER_DOCS_PATH = "/api/docs"
