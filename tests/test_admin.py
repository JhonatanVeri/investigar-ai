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
