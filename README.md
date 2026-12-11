# Oxidized Switch Restore

When an access switch dies, this gets its replacement running with the exact config the old one had, without retyping anything. It pulls the failed switch's last backup from **Oxidized**, cleans it up, and pushes it to the new switch over SSH with **Netmiko**.

Built for a two-site hotel and casino infrastructure lab (BAIST Network Management capstone).

## How it works

```
Oxidized (config backups)          Replacement switch
        |                                   ^
        |  1. GET /node/fetch/<switch>      |  3. SSH: send config, write mem
        v                                   |
   config_puller.py  --2. clean-->  netmiko_pusher.py
```

1. **Pull:** download the old switch's latest config from the Oxidized REST API.
2. **Clean:**
   - drop Oxidized's header so the config starts at `version`
   - remove the management interface block (`interface Vlan52`), so the temporary IP the new switch booted with stays up while the config is applied
   - skip comments and `end`
3. **Push:** connect over SSH, apply the config, and save it to startup-config.

## Usage

```bash
pip install -r requirements.txt

# Look at what would be pushed without touching any device
python main.py --node ASW-02 --pull-only

# Pull and push in one go (prompts for the SSH password and enable secret)
python main.py --base-url http://oxidized.example.local:8888 \
               --node ASW-02 --host 192.0.2.200 --username netadmin

# Push a config you've already reviewed or edited
python main.py --push-only --host 192.0.2.200 --username netadmin \
               --config /tmp/oxidized-restore/replace.cfg
```

Files are written to `/tmp/oxidized-restore/`: `raw.cfg` (as downloaded), `staged.cfg` (header removed), `replace.cfg` (what gets pushed) and `session.log`.

## Design notes

- **No credentials in code or arguments.** Passwords are prompted for with `getpass`, or read from `SWITCH_PASSWORD` / `SWITCH_SECRET`, so they never end up in shell history.
- **Review before push.** `--pull-only` stages the config so you can read it before it touches a device.
- **Oxidized as the source.** The backups the team already takes become the restore path, with no extra copies to keep in sync.
- `.gitignore` keeps pulled configs and session logs out of the repo, because they contain real device data.

## What I learned

I learned that a backup is only half of disaster recovery: what counts is how fast you can put it back. Oxidized was already saving every switch config, but restoring one meant copying it by hand. Turning that into a tool showed me that a raw backup isn't ready to push. Oxidized adds its own header, and the backup contains the old switch's management interface, which would overwrite the temporary IP I was connected through and cut off my own SSH session mid-push. Stripping the header and leaving interface Vlan52 untouched solved both.

I also learned to build in a safety check. --pull-only lets me review exactly what will be pushed before anything touches a device, and Netmiko's session log records what happened afterwards.

---
Example values (oxidized.example.local, 192.0.2.0/24, ASW-02) are placeholders; the lab used its own addressing.
