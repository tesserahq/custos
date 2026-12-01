from uuid import uuid4

from app.models.user import User


def _create_user(db, faker, email: str, service_account: bool = False) -> User:
    user = User(
        email=email,
        first_name=faker.first_name(),
        last_name=faker.last_name(),
        provider="google",
        external_id=faker.uuid4(),
        service_account=service_account,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


class TestServiceAccountRouter:
    """Test cases for the service account endpoints."""

    def test_list_service_accounts_only_returns_service_accounts(
        self, client, db, faker
    ):
        token = "zz_sa_list_token"
        regular = _create_user(db, faker, f"{token}_regular@example.com")
        service = _create_user(
            db, faker, f"{token}_service@example.com", service_account=True
        )

        response = client.get("/service-accounts")
        assert response.status_code == 200
        ids = [u["id"] for u in response.json()["items"]]
        assert str(service.id) in ids
        assert str(regular.id) not in ids
        assert all(u["service_account"] for u in response.json()["items"])

    def test_list_service_accounts_search(self, client, db, faker):
        token = "zz_sa_search_token"
        service = _create_user(db, faker, f"{token}@example.com", service_account=True)
        _create_user(db, faker, "zz_sa_other@example.com", service_account=True)

        response = client.get(f"/service-accounts?q={token}")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["id"] == str(service.id)

    def test_list_users_excludes_service_accounts(self, client, db, faker):
        token = "zz_users_exclude_token"
        regular = _create_user(db, faker, f"{token}_regular@example.com")
        _create_user(db, faker, f"{token}_service@example.com", service_account=True)

        response = client.get(f"/users/?q={token}")
        assert response.status_code == 200
        data = response.json()
        assert [u["id"] for u in data["items"]] == [str(regular.id)]

    def test_get_service_account_success(self, client, db, faker):
        service = _create_user(db, faker, "zz_sa_get@example.com", service_account=True)

        response = client.get(f"/service-accounts/{service.id}")
        assert response.status_code == 200
        assert response.json()["id"] == str(service.id)
        assert response.json()["service_account"] is True

    def test_get_service_account_rejects_regular_user(self, client, setup_user):
        response = client.get(f"/service-accounts/{setup_user.id}")
        assert response.status_code == 404
        assert "not a service account" in response.json()["detail"].lower()

    def test_get_service_account_not_found(self, client):
        response = client.get(f"/service-accounts/{uuid4()}")
        assert response.status_code == 404
