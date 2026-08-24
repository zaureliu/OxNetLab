# Security Policy

## Scope and model

OxNetLab is a **local-first** desktop observability tool. By design it:

- binds to `127.0.0.1` (loopback) unless explicitly reconfigured;
- runs **without authentication** — anyone with access to your user session can use the API;
- stores all telemetry in a local SQLite file on your machine;
- sends nothing to third parties (no analytics, no cloud, no telemetry).

Do not expose OxNetLab to untrusted networks. If you need LAN access, you do so at your own risk and should place your own authentication proxy in front.

## Data processed

- Local system metrics (CPU, RAM, disks, network interface counters, uptime, process count).
- Results of probes to destinations **you configure** (ICMP latency/loss, DNS resolutions, HTTP status codes).
- Alert records derived from the above.

No credentials, browsing data or file contents are collected.

## Supported versions

Only the latest tagged release receives security fixes while the project is active.

## Reporting a vulnerability

No private security contact channel exists yet. After this repository is published on GitHub, please use **GitHub Security Advisories** (repository → Security → Report a vulnerability) for private reports. Until then, do not publish exploit details; hold them until a reporting channel is announced.

Please include: affected version/commit, environment (Windows version), reproduction steps and impact assessment.
