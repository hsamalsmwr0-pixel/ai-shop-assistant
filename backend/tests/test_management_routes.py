from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_management_routes_are_registered() -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/tenants/{tenant_id}/products" in paths
    assert "/api/v1/tenants/{tenant_id}/orders" in paths
    assert "/api/v1/conversations/{conversation_id}/handoff" in paths
    assert "/api/v1/orders/{order_id}/confirm" in paths
