import sys
from pathlib import Path

from backend.config import Settings

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from respaldo import depurar  # noqa: E402


def test_cerrar_sesion_anula_la_cookie_copiada(admin, cliente):
    copia = cliente()
    copia.cookies.set("investigar_sesion", admin.cookies["investigar_sesion"])
    assert copia.get("/api/sessions").status_code == 200
    admin.post("/api/auth/logout")
    assert copia.get("/api/sessions").status_code == 401


def test_un_env_antiguo_no_impide_arrancar(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DATABASE_URL=postgres://u:p@h/db\nAPP_ENV=development\n", encoding="utf-8")
    assert Settings(_env_file=env).allowed_origins.startswith("http://localhost:8080")


def test_las_copias_se_guardan_por_dia_y_semana(tmp_path):
    for dia in range(1, 29):
        for hora in ("080000", "200000"):
            (tmp_path / f"investigar_202602{dia:02d}_{hora}.json").write_text("{}")
    depurar(tmp_path, dias=3, semanas=3)
    assert sorted(f.name[11:-5] for f in tmp_path.iterdir()) == [
        "20260215_200000", "20260222_200000", "20260226_200000", "20260227_200000", "20260228_200000"]
