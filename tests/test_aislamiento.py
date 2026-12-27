def test_un_usuario_no_toca_lo_de_otro(admin, usuario):
    sid = admin.post("/api/sessions", json={"tab": "chat", "title": "de ana"}).json()["id"]
    cid = admin.post("/api/citations", json={"title": "t", "apa": "a", "ieee": "b"}).json()["id"]

    assert usuario.get("/api/sessions").json() == []
    assert usuario.get("/api/citations").json() == []
    assert usuario.get(f"/api/sessions/{sid}").status_code == 404
    assert usuario.get(f"/api/sessions/{sid}/messages").status_code == 404
    assert usuario.patch(f"/api/sessions/{sid}", json={"title": "x"}).status_code == 404
    assert usuario.post(f"/api/sessions/{sid}/messages", json={"role": "user", "content": "x"}).status_code == 404
    assert usuario.delete(f"/api/citations/{cid}").status_code == 404
    assert usuario.delete(f"/api/sessions/{sid}").status_code == 404
    usuario.delete("/api/citations")

    assert len(admin.get("/api/sessions").json()) == 1
    assert len(admin.get("/api/citations").json()) == 1
