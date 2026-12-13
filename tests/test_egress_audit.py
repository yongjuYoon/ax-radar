"""Static audit of what the package may import and call. An allowlist: a new import must be added here."""
import ast
import tomllib

from helpers import ROOT, imports_of, python_files

PACKAGE = ROOT / "ax_radar"
ALLOWED = {"argparse", "calendar", "collections.abc", "dataclasses", "datetime", "gzip", "hashlib", "html",
           "io", "json", "math", "os", "pathlib", "re", "shlex", "shutil", "sys", "time", "typing", "urllib.parse", "yaml"}
ONLY_IN = {"urllib.request": "collect.py", "feedparser": "collect.py", "http.server": "serve.py",
           "subprocess": "admin.py", "secrets": "admin.py", "threading": "admin.py",
           "concurrent.futures": "admin.py"}


def trees():
    return [(path, ast.parse(path.read_text(encoding="utf-8"))) for path in python_files(PACKAGE)]


def owners_of(tree, match):
    """Names of the top-level definitions that contain a node for which match(node) is true."""
    return {getattr(top, "name", "<module>") for top in tree.body for node in ast.walk(top) if match(node)}


def is_attr(node, base, attr=None):
    return (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == base
            and (attr is None or node.attr == attr))


def test_package_imports_only_allowed_modules():
    assert python_files(PACKAGE)
    for path in python_files(PACKAGE):
        for name in imports_of(path):
            if name.startswith(".") or name == "ax_radar" or name.startswith("ax_radar."):
                continue
            assert name in ALLOWED or ONLY_IN.get(name) == path.name, f"{path.name}: {name}"


def test_restricted_modules_are_imported_plainly():
    for path, tree in trees():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.asname, f"{path.name}: import {alias.name} as {alias.asname}"
            if isinstance(node, ast.ImportFrom):
                assert node.module not in {"urllib.request", "feedparser", "os", "urllib"}, f"{path.name}: {node.module}"


def test_urllib_request_is_used_only_by_fetch_url_and_its_redirect_handler():
    for path, tree in trees():
        owners = owners_of(tree, lambda node: is_attr(node, "urllib", "request"))
        expected = {"fetch_url", "_SameHostRedirect"} if path.name == "collect.py" else set()
        assert owners == expected, path.name


def test_feedparser_is_called_once_with_a_byte_stream():
    uses = []
    for path, tree in trees():
        for top in tree.body:
            uses += [(path.name, getattr(top, "name", "<module>"), node)
                     for node in ast.walk(top) if is_attr(node, "feedparser")]
    assert [(name, owner, node.attr) for name, owner, node in uses] == [("collect.py", "parse_feed", "parse")]
    tree = ast.parse((PACKAGE / "collect.py").read_text(encoding="utf-8"))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and is_attr(node.func, "feedparser", "parse")]
    assert len(calls) == 1 and not calls[0].keywords and len(calls[0].args) == 1
    argument = calls[0].args[0]
    assert isinstance(argument, ast.Call) and is_attr(argument.func, "io", "BytesIO")


def test_os_is_used_only_for_environ_killpg_and_cpu_count_in_admin_and_nothing_is_evaluated():
    for path, tree in trees():
        for node in ast.walk(tree):
            if is_attr(node, "os"):
                assert node.attr == "environ" or (node.attr in ("killpg", "cpu_count") and path.name == "admin.py"), \
                    f"{path.name}: os.{node.attr}"
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in {"eval", "exec", "compile", "__import__"}, f"{path.name}: {node.func.id}"


def test_runtime_dependencies_are_exactly_two():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    names = sorted(dep.split(">")[0].split("=")[0].split("<")[0].strip().lower() for dep in project["dependencies"])
    assert names == ["feedparser", "pyyaml"]
