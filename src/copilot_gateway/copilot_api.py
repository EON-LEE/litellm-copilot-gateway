"""Deterministic copilot-api install, named-model identity guard, and launch command.

copilot-api is installed with npm into a private, version-pinned prefix under
the data dir (no npx cache lookup, no PATH ambiguity). Its bundled server is
patched so a named Claude model is never swapped for Copilot's "small model",
and it receives the gateway's login through its environment (``token_env``).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

PACKAGE = "@jeffreycao/copilot-api"
EXPECTED_VERSION = "2.6.15"
# engines.node of the pinned package (checked against the installed package.json in tests).
NODE_MINIMUM = (22, 13, 0)
NODE_LABEL = "22.13"
TOKEN_ENV = "COPILOT_API_GITHUB_TOKEN"
MARKER = "// PATCHED (local): preserve explicitly requested Copilot model"
LEGACY_BRANCH = '''\tif (!state.tokenBasedBilling && !shouldUseClaudeAutoModel) {
\t\tconst tools = anthropicPayload.tools;
\t\tconst noTools = !tools || tools.length === 0;
\t\tif (anthropicBeta && noTools && compactType === 0) anthropicPayload.model = getSmallModel();
\t}
'''
BRANCH = '''\tif (!state.tokenBasedBilling && !shouldUseClaudeAutoModel) {
\t\tconst tools = anthropicPayload.tools;
\t\tconst noTools = !tools || tools.length === 0;
\t\tif (anthropicBeta && noTools && compactType === 0) {
\t\t\tconst smallModel = getSmallModel();
\t\t\tconsola.debug(`Claude Code warmup small model: ${anthropicPayload.model} -> ${smallModel}`);
\t\t\tanthropicPayload.model = smallModel;
\t\t}
\t}
'''
PREFIX = '''\tconst anthropicBeta = c.req.header("anthropic-beta");
\tlogger$9.debug("Anthropic Beta header:", anthropicBeta);
'''
SUFFIX = '\tif (compactType) logger$9.debug("Compact request type:", compactType);\n'
SYSTEM_BLOCKS_MARKER = "// PATCHED (local): keep non-text system blocks"
SYSTEM_BLOCKS_ANCHOR = '''\treturn content.flatMap((block) => {
\t\tconst normalized = normalizeSystemStringForMerge(block.text);
'''
SYSTEM_BLOCKS_PATCHED = SYSTEM_BLOCKS_ANCHOR.replace(
    "\t\tconst normalized",
    '\t\tif (typeof block?.text !== "string") return [block]; ' + SYSTEM_BLOCKS_MARKER + "\n\t\tconst normalized",
)


class CopilotApiError(RuntimeError):
    pass


def unique_match(pattern, source, label):
    matches = re.findall(pattern, source)
    if len(matches) != 1:
        raise CopilotApiError(f"unexpected {label}; upstream may have changed")
    return matches[0]


def imported_bundle(source_path, prefix, dynamic=False):
    specifier = r'"(\./' + prefix + r'-[\w-]+\.js)"'
    pattern = r'await import\(' + specifier + r'\)' if dynamic else r'from ' + specifier
    name = unique_match(pattern, source_path.read_text(encoding="utf-8"), f"{prefix} bundle import")
    target = (source_path.parent / name).resolve(strict=True)
    if target.parent != source_path.parent.resolve():
        raise CopilotApiError("imported bundle escapes package directory; upstream may have changed")
    return target


def app_dir(config_source, environ=None):
    """Derive copilot-api's APP_DIR from the installed paths.ts expressions."""
    environ = os.environ if environ is None else environ
    source = config_source.read_text(encoding="utf-8")
    literal = r'"(?:[^"\\]|\\.)*"'
    components = unique_match(
        r'const DEFAULT_DIR = path\.join\(os\.homedir\(\), (' + literal +
        r'(?:, ' + literal + r')*)\);', source, "default config directory",
    )
    env_name = unique_match(r'const APP_DIR = process\.env\.(\w+) \|\| DEFAULT_DIR;',
                            source, "config home expression")
    default_home = Path.home().joinpath(*json.loads("[" + components + "]"))
    return Path(environ.get(env_name) or default_home)


def config_path(config_source, environ=None):
    source = config_source.read_text(encoding="utf-8")
    filename = unique_match(r'CONFIG_PATH: path\.join\(APP_DIR, ("(?:[^"\\]|\\.)*")\)',
                            source, "config path expression")
    return app_dir(config_source, environ) / json.loads(filename)


def check_identity_options(path):
    """Read config without invoking upstream getConfig(), which can write it."""
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return
    try:
        config = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        raise CopilotApiError("Copilot API config must contain valid JSON") from None
    if not isinstance(config, dict):
        raise CopilotApiError("Copilot API config must be a JSON object")
    mappings = config.get("modelMappings", {})
    auto_model = config.get("claudeAutoModel", "")
    if not isinstance(mappings, dict) or not isinstance(auto_model, str):
        raise CopilotApiError("modelMappings must be an object and claudeAutoModel must be a string")
    if mappings or auto_model.strip():
        raise CopilotApiError(
            "disable cross-model mappings (modelMappings) and claudeAutoModel "
            f"in {path} before starting this gateway; configuration was not changed"
        )


def patch_identity(server):
    source = server.read_text(encoding="utf-8")
    anchors = [PREFIX + branch + SUFFIX for branch in (LEGACY_BRANCH, BRANCH)]
    new = PREFIX + "\t" + MARKER + "\n" + SUFFIX
    assignments = re.findall(r"\banthropicPayload\.model\s*=\s*(?:getSmallModel\b|smallModel\b)", source)
    unique_boundaries = source.count(PREFIX) == 1 and source.count(SUFFIX) == 1
    if unique_boundaries and source.count(new) == 1 and source.count(MARKER) == 1 and not assignments:
        return False
    matches = [anchor for anchor in anchors if source.count(anchor) == 1]
    if not unique_boundaries or MARKER in source or len(matches) != 1 or len(assignments) != 1:
        raise CopilotApiError("unexpected implicit model-substitution anchor; upstream may have changed")
    _replace_bundle(server, source.replace(matches[0], new))
    return True


def patch_system_blocks(server):
    """Pass non-text blocks (images, documents) of mid-conversation system messages through.

    Upstream reads ``block.text.startsWith`` on every block and returns 500
    "Cannot read properties of undefined (reading 'startsWith')" otherwise."""
    source = server.read_text(encoding="utf-8")
    if source.count(SYSTEM_BLOCKS_PATCHED) == 1 and source.count(SYSTEM_BLOCKS_ANCHOR) == 0:
        return False
    if source.count(SYSTEM_BLOCKS_ANCHOR) != 1 or SYSTEM_BLOCKS_MARKER in source:
        raise CopilotApiError("unexpected system-message merge anchor; upstream may have changed")
    _replace_bundle(server, source.replace(SYSTEM_BLOCKS_ANCHOR, SYSTEM_BLOCKS_PATCHED))
    return True


def _replace_bundle(server, updated):
    # Replace atomically so another startup cannot load a partly-written bundle.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=server.parent,
                                         prefix=".copilot-identity-", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(updated)
        temporary.chmod(server.stat().st_mode)
        os.replace(temporary, server)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return True


def install_root(home):
    return Path(home) / "copilot-api" / EXPECTED_VERSION


def package_dir(home):
    return install_root(home) / "node_modules" / Path(*PACKAGE.split("/"))


def verify_package(package):
    """Return (entry, server, config) bundles of a verified 2.6.15 install."""
    try:
        manifest = json.loads((package / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise CopilotApiError(f"{PACKAGE} is not installed at {package}") from None
    if not isinstance(manifest, dict) or manifest.get("name") != PACKAGE:
        raise CopilotApiError(f"{package} is not the expected {PACKAGE} package")
    if manifest.get("version") != EXPECTED_VERSION:
        raise CopilotApiError(f"Copilot API must be the verified version {EXPECTED_VERSION}; refusing to start")
    binaries = manifest.get("bin")
    if not isinstance(binaries, dict) or binaries.get("copilot-api") != "./dist/main.js":
        raise CopilotApiError("unexpected Copilot API package executable; upstream may have changed")
    entry = (package / "dist" / "main.js").resolve(strict=True)
    start = imported_bundle(entry, "start", dynamic=True)
    server = imported_bundle(start, "server", dynamic=True)
    config = imported_bundle(start, "config")
    return entry, server, config


def node_version(node):
    """(major, minor, patch) from `node --version`, or None when it cannot be read."""
    try:
        result = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    match = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", result.stdout.strip())
    return tuple(int(part) for part in match.groups()) if match else None


def node_executable():
    node = shutil.which("node")
    if not node:
        raise CopilotApiError(f"Node.js {NODE_LABEL} or newer is required on PATH for copilot-api")
    version = node_version(node)
    if version is None or version < NODE_MINIMUM:
        found = "v" + ".".join(map(str, version)) if version else "an unreadable version"
        raise CopilotApiError(f"copilot-api {EXPECTED_VERSION} needs Node.js {NODE_LABEL} or newer; "
                              f"{node} is {found}")
    return node


def ensure_installed(home, environ=None, log=print):
    environ = os.environ if environ is None else environ
    package = package_dir(home)
    try:
        verify_package(package)
        return package
    except CopilotApiError:
        pass
    npm = shutil.which("npm")
    if not npm:
        raise CopilotApiError(f"npm is required to install copilot-api (install Node.js {NODE_LABEL} or newer)")
    root = install_root(home)
    root.mkdir(parents=True, exist_ok=True)
    source = environ.get("CCGW_COPILOT_API_SOURCE") or f"{PACKAGE}@{EXPECTED_VERSION}"
    command = [npm, "install", "--prefix", str(root), "--no-audit", "--no-fund", "--omit=dev",
               "--no-save", "--loglevel=error", source]
    registry = environ.get("CCGW_NPM_REGISTRY")
    if registry:
        command[2:2] = ["--registry", registry]
    log(f"Installing {source} into {root} ...")
    result = subprocess.run(command, text=True, capture_output=True)
    if result.returncode != 0:
        raise CopilotApiError(
            f"npm install failed ({result.returncode}): {result.stderr.strip()[-800:]}\n"
            "Hint: set CCGW_NPM_REGISTRY=https://registry.npmjs.org/ if your npm mirror lacks this package, "
            "or CCGW_COPILOT_API_SOURCE=<path to an `npm pack` tarball> for offline installs."
        )
    verify_package(package)
    return package


def token_env(token, environ=None):
    """Hand copilot-api the gateway's login; it reads this variable before its own github_token file.

    Without this, a token that copilot-api stored earlier (possibly another
    account) would serve inference while the catalog used the gateway login.
    The OAuth-app and GitHub Enterprise modes keep copilot-api's own login.
    """
    environ = os.environ if environ is None else environ
    if environ.get("COPILOT_API_OAUTH_APP") or environ.get("COPILOT_API_ENTERPRISE_URL"):
        return {}
    return {TOKEN_ENV: token}


def check_token_env(package):
    """Fail closed unless the installed bundle prefers TOKEN_ENV over its own token file."""
    source = "\n".join(path.read_text(encoding="utf-8") for path in sorted((Path(package) / "dist").glob("*.js")))
    resolver = re.findall(r"async function resolveGitHubToken\(cliToken\) \{(.*?)\n\}", source, re.DOTALL)
    body = resolver[0] if len(resolver) == 1 else ""
    env_read, file_read = body.find("readGitHubTokenFromEnv()"), body.find("await readGitHubToken()")
    if source.count(f'process.env["{TOKEN_ENV}"]') != 1 or not 0 <= env_read < file_read:
        raise CopilotApiError(f"unexpected {TOKEN_ENV} handling; upstream may have changed")


TRANSPORT_KEY = "useResponsesApiWebSocket"
WEB_SEARCH_KEY = "messageApiWebSearchModel"


def _read_config(path):
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raw = ""
    try:
        config = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        raise CopilotApiError("Copilot API config must contain valid JSON") from None
    if not isinstance(config, dict):
        raise CopilotApiError("Copilot API config must be a JSON object")
    return config


def _write_config(path, config):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=path.parent,
                                         prefix=".config-", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(json.dumps(config, indent=2) + "\n")
        if path.exists():
            temporary.chmod(path.stat().st_mode)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def enforce_http_transport(path, config_source=None):
    """Pin copilot-api to HTTP SSE for Responses streaming.

    Copilot's ``ws:/responses`` transport fails mid-stream for some models
    (gpt-5-mini: ``internal_error``) while HTTP SSE works for every model.
    Only this one key is touched; returns True when the file was changed.
    """
    if config_source is not None and \
            f"getConfig().{TRANSPORT_KEY} ?? true" not in config_source.read_text(encoding="utf-8"):
        raise CopilotApiError(f"unexpected {TRANSPORT_KEY} handling; upstream may have changed")
    config = _read_config(path)
    if config.get(TRANSPORT_KEY) is False:
        return False
    config[TRANSPORT_KEY] = False
    _write_config(path, config)
    return True


def web_search_default(config_source):
    """copilot-api's built-in Claude Code WebSearch model (exact expression, fail-closed)."""
    literal = unique_match(r'getConfig\(\)\.' + WEB_SEARCH_KEY + r' \?\? ("(?:[^"\\]|\\.)*")',
                           config_source.read_text(encoding="utf-8"), "web search model expression")
    return json.loads(literal)


def sync_web_search_model(path, config_source, available, override=None):
    """Keep copilot-api's Claude Code WebSearch helper on a model this account offers.

    copilot-api persists its defaults, so an older install keeps a retired
    model (e.g. gpt-5-mini) and every WebSearch fails. An offered model, an
    explicit "" (disabled) and provider aliases ("provider/model") are kept;
    a retired one moves to copilot-api's own default. Only this key is
    touched. Returns (old, new) when changed, (old, None) when nothing
    offered can replace it, else None.
    """
    default = web_search_default(config_source)
    config = _read_config(path)
    current = config.get(WEB_SEARCH_KEY, default)
    if not isinstance(current, str):
        raise CopilotApiError(f"{WEB_SEARCH_KEY} in {path} must be a string")
    if override:
        if override not in available:
            raise CopilotApiError(f"CCGW_WEBSEARCH_MODEL={override} is not an OpenAI Responses model "
                                  "offered by this Copilot account (see `ccgw models`)")
        target = override
    elif not current.strip() or "/" in current or current in available:
        return None
    elif default in available:
        target = default
    else:
        return current, None
    if current == target:
        return None
    config[WEB_SEARCH_KEY] = target
    _write_config(path, config)
    return current, target


def sync_installed_web_search(home, available, override=None, environ=None):
    _, _, config = verify_package(package_dir(home))
    return sync_web_search_model(config_path(config, environ), config, available, override)


def prepare(home, port, environ=None):
    """Validate + patch the install and return the launch command (the token goes via token_env)."""
    package = package_dir(home)
    entry, server, config = verify_package(package)
    path = config_path(config, environ)
    check_identity_options(path)
    enforce_http_transport(path, config)
    check_token_env(package)
    patch_identity(server)
    patch_system_blocks(server)
    return [node_executable(), str(entry), "start", "--port", str(port)]


if __name__ == "__main__":  # pragma: no cover - debugging helper
    print(verify_package(Path(sys.argv[1])))
