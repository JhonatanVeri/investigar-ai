from backend.routers.documents import elegir


def _subir(c, nombre, texto, proyecto=None):
    datos = {"project_id": str(proyecto)} if proyecto else {}
    return c.post("/api/documents", files={"file": (nombre, texto.encode())}, data=datos)


def test_agrupar_y_filtrar(admin):
    p = admin.post("/api/projects", json={"name": "Tesis"}).json()["id"]
    dentro = admin.post("/api/sessions", json={"title": "dentro", "project_id": p}).json()["id"]
    admin.post("/api/sessions", json={"title": "fuera"})
    admin.post("/api/citations", json={"title": "c1", "apa": "a", "ieee": "b", "project_id": p})
    admin.post("/api/citations", json={"title": "c2", "apa": "a", "ieee": "b"})
    _subir(admin, "a.txt", "hola", p)

    assert [s["title"] for s in admin.get(f"/api/sessions?project_id={p}").json()] == ["dentro"]
    assert len(admin.get("/api/sessions").json()) == 2
    assert len(admin.get(f"/api/documents?project_id={p}").json()) == 1

    admin.delete(f"/api/citations?project_id={p}")  # solo las del proyecto
    assert [c["title"] for c in admin.get("/api/citations").json()] == ["c2"]

    assert admin.delete(f"/api/projects/{p}").status_code == 204  # nada se pierde
    assert admin.get(f"/api/sessions/{dentro}").json()["project_id"] is None
    assert len(admin.get("/api/documents").json()) == 1


def test_mover_conversacion(admin):
    p = admin.post("/api/projects", json={"name": "P"}).json()["id"]
    s = admin.post("/api/sessions", json={}).json()["id"]
    assert admin.patch(f"/api/sessions/{s}", json={"project_id": p}).json()["project_id"] == p
    assert admin.patch(f"/api/sessions/{s}", json={"title": "t"}).json()["project_id"] == p
    assert admin.patch(f"/api/sessions/{s}", json={"project_id": None}).json()["project_id"] is None


def test_proyectos_y_documentos_ajenos(admin, usuario):
    p = admin.post("/api/projects", json={"name": "de ana"}).json()["id"]
    d = _subir(admin, "secreto.txt", "dato privado").json()["id"]

    assert usuario.get("/api/projects").json() == []
    assert usuario.get("/api/documents").json() == []
    assert usuario.post("/api/sessions", json={"project_id": p}).status_code == 404
    assert usuario.patch(f"/api/projects/{p}", json={"name": "x"}).status_code == 404
    assert usuario.delete(f"/api/projects/{p}").status_code == 404
    assert usuario.delete(f"/api/documents/{d}").status_code == 404
    assert usuario.post("/api/documents/context", json={"ids": [d], "pregunta": "dato"}).status_code == 404
    assert _subir(usuario, "b.txt", "x", p).status_code == 404


def test_contexto_de_varios_documentos(admin):
    a = _subir(admin, "uno.txt", "La fotosíntesis ocurre en los cloroplastos.").json()["id"]
    b = _subir(admin, "dos.txt", "La mitocondria produce energía.").json()["id"]
    r = admin.post("/api/documents/context", json={"ids": [a, b], "pregunta": "energía"}).json()
    assert "[uno.txt]" in r["contexto"] and "[dos.txt]" in r["contexto"] and r["completo"]


def test_si_no_cabe_se_eligen_las_partes_relacionadas():
    relleno = [{"doc": 1, "orden": i, "etiqueta": "[a]", "texto": "relleno " * 100} for i in range(20)]
    clave = {"doc": 1, "orden": 20, "etiqueta": "[a]", "texto": "la cuantización reduce memoria"}
    otro = {"doc": 2, "orden": 21, "etiqueta": "[b]", "texto": "tema distinto"}
    elegidos = elegir(relleno + [clave, otro], "¿qué hace la cuantización?", presupuesto=2000)
    assert clave in elegidos and otro in elegidos
    assert sum(len(f["texto"]) for f in elegidos) <= 2000


def test_instrucciones_y_archivos_del_proyecto(admin, usuario):
    p = admin.post("/api/projects", json={"name": "Tesis", "instructions": "Responde en APA"}).json()["id"]
    admin.patch(f"/api/projects/{p}", json={"name": "Tesis 2"})
    _subir(admin, "dentro.txt", "dato del proyecto", p)
    _subir(admin, "fuera.txt", "otro dato")

    ficha = admin.get("/api/projects").json()[0]
    assert (ficha["name"], ficha["instructions"], ficha["documentos"]) == ("Tesis 2", "Responde en APA", 1)

    r = admin.post("/api/documents/context", json={"project_id": p, "pregunta": "dato"}).json()
    assert "dentro.txt" in r["contexto"] and "fuera.txt" not in r["contexto"]
    assert admin.post("/api/documents/context", json={"pregunta": "dato"}).status_code == 422
    assert usuario.post("/api/documents/context", json={"project_id": p, "pregunta": "x"}).status_code == 404
    assert usuario.patch(f"/api/projects/{p}", json={"instructions": "otra"}).status_code == 404
