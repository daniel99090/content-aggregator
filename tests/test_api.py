from readdesk.demo import seed_demo


def test_dashboard_health_and_security_headers(client):
    response = client.get("/")
    assert response.status_code == 200 and b"ReadDesk" in response.data
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert client.get("/api/health").json == {"status": "ok"}


def test_duplicate_source_and_invalid_fields(client, source):
    assert client.post("/api/feeds", json={"name": "Again", "url": "https://example.com/feed.xml#fragment"}).status_code == 409
    assert client.post("/api/feeds", json={"name": "Bad", "url": "http://127.0.0.1/"}).status_code == 400
    assert client.post("/api/feeds", json={"name": "Bad", "url": "https://example.com/feed", "is_demo": True}).status_code == 400
    assert client.get(f"/api/feeds/{source}").status_code == 200


def test_cross_origin_and_non_json_writes_rejected(client):
    assert client.post("/api/feeds", json={}, headers={"Origin": "https://untrusted.example"}).status_code == 403
    assert client.post("/api/feeds", data="name=x").status_code == 415


def test_search_paging_and_read_saved_filters(client, sessions):
    seed_demo(sessions)
    assert len(client.get("/api/articles?q=duplicates").json["items"]) == 1
    page = client.get("/api/articles?size=2").json
    assert len(page["items"]) == 2 and page["has_more"]
    article_id = page["items"][0]["id"]
    assert client.patch(f"/api/articles/{article_id}", json={"is_read": True, "is_saved": True}).status_code == 200
    assert len(client.get("/api/articles?view=unread").json["items"]) == 3
    assert len(client.get("/api/articles?view=saved").json["items"]) == 1
    assert client.get("/api/summary").json == {"feeds": 1, "articles": 4, "unread": 3, "saved": 1}


def test_invalid_flags_pages_and_missing_records(client, source):
    assert client.patch(f"/api/feeds/{source}", json={"enabled": "false"}).status_code == 400
    assert client.patch("/api/articles/999", json={"is_read": True}).status_code == 404
    assert client.patch("/api/articles/999", json={"is_read": 1}).status_code == 400
    assert client.get("/api/articles?page=0").status_code == 400
    assert client.get("/api/articles?size=101").status_code == 400
    assert client.get("/api/articles?view=unknown").status_code == 400


def test_demo_refresh_history_and_pause(client, sessions):
    seed_demo(sessions)
    source_id = client.get("/api/feeds").json["items"][0]["id"]
    response = client.post(f"/api/feeds/{source_id}/refresh", json={})
    assert response.status_code == 200 and response.json["added"] == 0
    runs = client.get(f"/api/feeds/{source_id}/runs").json["items"]
    assert len(runs) == 2
    client.patch(f"/api/feeds/{source_id}", json={"enabled": False})
    assert client.post(f"/api/feeds/{source_id}/refresh", json={}).status_code == 409
