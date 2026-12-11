"""Push a staged config to a Cisco IOS switch over SSH with Netmiko."""
from pathlib import Path

from netmiko import ConnectHandler

from config_puller import REPLACE_OUT

SESSION_LOG = Path("/tmp/oxidized-restore/session.log")
SKIP_PREFIXES = ("!", "end", "Building configuration", "Current configuration")


def load_push_commands(config_path: Path = REPLACE_OUT) -> list[str]:
    """Read the config file and drop comments, blank lines and non-config lines."""
    commands = []
    with open(config_path, "r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            stripped = line.strip()
            if not stripped or stripped.startswith(SKIP_PREFIXES):
                continue
            commands.append(line)
    return commands


def push_config(host: str, username: str, password: str, secret: str = "",
                config_path: Path = REPLACE_OUT, session_log: Path = SESSION_LOG,
                timeout: int = 120) -> None:
    """Apply the config, then save it to startup-config."""
    commands = load_push_commands(config_path)
    print(f"Loaded {len(commands)} config commands from {config_path}")

    session_log.parent.mkdir(parents=True, exist_ok=True)
    device = {
        "device_type": "cisco_ios",
        "host": host,
        "username": username,
        "password": password,
        "secret": secret,
        "timeout": timeout,
        "session_log": str(session_log),
    }

    with ConnectHandler(**device) as conn:
        if secret:
            conn.enable()
        output = conn.send_config_set(commands, exit_config_mode=True, read_timeout=timeout)
        print(output)
        print(conn.save_config())
    print(f"Session log: {session_log} (contains device output; don't commit it)")
