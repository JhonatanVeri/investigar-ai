from conftest import CLAVE


def test_un_usuario_normal_no_administra(usuario):
    assert usuario.get("/api/admin/usuarios").status_code == 403
    assert usuario.post("/api/admin/usuarios", json={"usuario": "zzz", "clave": CLAVE}).status_code == 403
    assert usuario.patch("/api/admin/usuarios/1", json={"activo": False}).status_code == 403


def test_desactivar_expulsa(admin, usuario, cliente):
    assert admin.patch("/api/admin/usuarios/2", json={"activo": False}).status_code == 200
    assert usuario.get("/api/sessions").status_code == 401
    r = cliente("10.0.0.4").post("/api/auth/login", json={"usuario": "beto", "clave": CLAVE})
    assert r.status_code == 403


def test_la_cuenta_admin_no_se_modifica(admin):
    assert admin.patch("/api/admin/usuarios/1", json={"activo": False}).status_code == 400


def test_nombrar_y_quitar_otro_administrador(admin, usuario):
    assert usuario.get("/api/admin/usuarios").status_code == 403
    assert admin.patch("/api/admin/usuarios/2", json={"admin": True}).status_code == 200
    lista = usuario.get("/api/admin/usuarios").json()
    assert [(u["admin"], u["yo"]) for u in lista] == [(True, False), (True, True)]
    # a otro administrador solo se le puede quitar el rol; a uno mismo, nada
    assert admin.delete("/api/admin/usuarios/2").status_code == 400
    assert admin.patch("/api/admin/usuarios/2", json={"activo": False}).status_code == 400
    assert usuario.patch("/api/admin/usuarios/2", json={"admin": False}).status_code == 400
    assert admin.patch("/api/admin/usuarios/2", json={"admin": False}).status_code == 200
    assert usuario.get("/api/admin/usuarios").status_code == 403


def test_una_cuenta_desactivada_no_recibe_el_rol(admin, usuario):
    admin.patch("/api/admin/usuarios/2", json={"activo": False})
    assert admin.patch("/api/admin/usuarios/2", json={"admin": True}).status_code == 400


def test_la_clave_restablecida_hay_que_cambiarla(admin, usuario, cliente):
    temporal = "temporal-12345"
    assert admin.patch("/api/admin/usuarios/2", json={"clave": temporal}).status_code == 200
    assert usuario.get("/api/sessions").status_code == 401  # la sesión anterior queda cerrada
    c = cliente("10.0.0.5")
    assert c.post("/api/auth/login", json={"usuario": "beto", "clave": temporal}).status_code == 200
    assert c.get("/api/auth/estado").json()["cambiar_clave"] is True
    assert c.get("/api/sessions").status_code == 403
    assert c.post("/api/auth/clave", json={"actual": temporal, "nueva": temporal}).status_code == 422
    assert c.post("/api/auth/clave", json={"actual": temporal, "nueva": CLAVE + "-mia"}).status_code == 200
    assert c.get("/api/sessions").status_code == 200
    assert c.get("/api/auth/estado").json()["cambiar_clave"] is False


def test_eliminar_un_usuario_borra_sus_datos(admin, usuario):
    s = usuario.post("/api/sessions", json={}).json()["id"]
    usuario.post(f"/api/sessions/{s}/messages", json={"role": "user", "content": "x"})
    usuario.post("/api/projects", json={"name": "P"})
    assert admin.delete("/api/admin/usuarios/1").status_code == 400
    assert admin.delete("/api/admin/usuarios/2").status_code == 204
    assert [u["usuario"] for u in admin.get("/api/admin/usuarios").json()] == ["ana"]
    assert usuario.get("/api/sessions").status_code == 401
