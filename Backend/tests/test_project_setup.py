import json

from dotenv import dotenv_values

from scripts import project_setup


def test_environment_roundtrip_and_permissions(tmp_path):
    env = tmp_path / ".env"
    project_setup.write_env(env, {"APP_NAME": "Alex's Project #1", "DB_PASSWORD": "a'\\b#c"})
    assert dotenv_values(env)["APP_NAME"] == "Alex's Project #1"
    assert dotenv_values(env)["DB_PASSWORD"] == "a'\\b#c"
    assert env.stat().st_mode & 0o777 == 0o600


def test_project_metadata_and_existing_configuration_are_preserved(tmp_path, monkeypatch):
    monkeypatch.setattr(project_setup, "ROOT", tmp_path)
    for folder in ("Frontend", "Admin/Frontend"):
        directory = tmp_path / folder
        directory.mkdir(parents=True)
        (directory / "package.json").write_text('{"name":"old","dependencies":{"react":"1"}}')
        (directory / "package-lock.json").write_text(
            '{"name":"old","packages":{"":{"name":"old"}}}'
        )
        (directory / "index.html").write_text("<title>Old</title>")
    (tmp_path / "README.md").write_text("# Old\nContent stays\n")
    project_setup.metadata("My Project", "my-project")
    assert (
        json.loads((tmp_path / "Frontend/package.json").read_text())["name"]
        == "my-project-frontend"
    )
    assert "My Project Administration" in (tmp_path / "Admin/Frontend/index.html").read_text()
    values = {"PROJECT_CONFIGURED": "true", "APP_NAME": "My Project", "DB_PASSWORD": "keep-me"}
    project_setup.write_env(tmp_path / ".env", values)
    monkeypatch.setattr(
        "builtins.input", lambda _: (_ for _ in ()).throw(AssertionError("No prompt expected"))
    )
    expected = {
        **values,
        "PROJECT_ROOT": str(tmp_path.resolve()),
        "COMPLEX_PASSWORD": "false",
    }
    assert project_setup.configure() == expected
    assert dict(dotenv_values(tmp_path / ".env")) == expected
