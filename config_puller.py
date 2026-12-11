"""Pull a switch's last backed-up config from Oxidized and stage it for pushing."""
import urllib.error
import urllib.request
from pathlib import Path

# Example defaults. Override with --base-url / --node, or the OXIDIZED_URL env var in main.py.
DEFAULT_BASE_URL = "http://oxidized.example.local:8888"
NODE_NAME = "ASW-02"
GROUP_NAME = "default"

WORK_DIR = Path("/tmp/oxidized-restore")
RAW_OUT = WORK_DIR / "raw.cfg"
STAGED_OUT = WORK_DIR / "staged.cfg"
REPLACE_OUT = WORK_DIR / "replace.cfg"

# Interfaces left out of the pushed config, so the temporary management IP
# the replacement switch booted with keeps working while the config is applied.
SKIP_INTERFACES = {"interface Vlan52"}


def fetch_config(base_url: str = DEFAULT_BASE_URL, group: str = GROUP_NAME,
                 node: str = NODE_NAME, timeout: int = 15) -> str:
    """Download the latest config for a node from the Oxidized REST API."""
    candidate_paths = [f"/node/fetch/{group}/{node}", f"/node/fetch/{node}"]
    last_err = None
    for path in candidate_paths:
        url = f"{base_url.rstrip('/')}{path}"
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                text = resp.read().decode("utf-8", errors="ignore")
                if text.strip():
                    return text
        except urllib.error.HTTPError as err:
            last_err = f"{url} -> HTTP {err.code}"
        except Exception as err:  # network errors, timeouts
            last_err = f"{url} -> {err}"
    raise RuntimeError(f"Failed to download config from Oxidized. Last error: {last_err}")


def filter_from_version(raw_text: str) -> list[str]:
    """Drop the header Oxidized adds; keep everything from the 'version' line on."""
    keep = False
    out_lines = []
    for line in raw_text.splitlines():
        if not keep and line.startswith("version "):
            keep = True
        if keep:
            out_lines.append(line)
    if not out_lines:
        raise RuntimeError("Downloaded text did not contain a 'version' line; is this a Cisco IOS config?")
    return out_lines


def strip_interfaces(lines: list[str], skip: set[str] = SKIP_INTERFACES) -> list[str]:
    """Remove whole interface blocks (the header line and its indented lines)."""
    out, skipping = [], False
    for line in lines:
        if line.startswith("interface "):
            skipping = line.strip() in skip
        elif not line.startswith((" ", "\t")):
            skipping = False
        if not skipping:
            out.append(line)
    return out


def pull_and_stage(base_url: str = DEFAULT_BASE_URL, group: str = GROUP_NAME,
                   node: str = NODE_NAME) -> Path:
    """Fetch, clean and save the config. Returns the path of the file to push."""
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    raw_text = fetch_config(base_url=base_url, group=group, node=node)
    RAW_OUT.write_text(raw_text if raw_text.endswith("\n") else raw_text + "\n", encoding="utf-8")

    staged = filter_from_version(raw_text)
    STAGED_OUT.write_text("\n".join(staged) + "\n", encoding="utf-8")

    replace = strip_interfaces(staged)
    REPLACE_OUT.write_text("\n".join(replace) + "\n", encoding="utf-8")

    print(f"Pulled {node} from {base_url}")
    print(f"Wrote {RAW_OUT}, {STAGED_OUT} and {REPLACE_OUT} ({len(replace)} lines to push)")
    return REPLACE_OUT
