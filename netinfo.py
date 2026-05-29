"""
netinfo.py — Show local IP, public IP, DNS servers, MAC address,
hostname/domain, and a connection speed test.

Usage:
    python netinfo.py

Optional dependencies (for full functionality):
    pip install requests speedtest-cli psutil
"""

import socket
import uuid
import platform
import subprocess
import re
import sys
import time


# ---------- helpers ----------

def section(title):
    print("\n" + "=" * 50)
    print(f" {title}")
    print("=" * 50)


def kv(label, value):
    print(f"  {label:<18} {value}")


# ---------- info gatherers ----------

def get_hostname_and_domain():
    hostname = socket.gethostname()
    try:
        fqdn = socket.getfqdn()
    except Exception:
        fqdn = "unavailable"
    # domain is the fqdn minus the host portion, if present
    domain = fqdn[len(hostname) + 1:] if fqdn.startswith(hostname + ".") else "(none)"
    return hostname, fqdn, domain


def get_local_ip():
    """Get the LAN IP by opening a UDP socket to an external address
    (no packets are actually sent)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception as e:
        return f"unavailable ({e})"


def get_mac_address():
    mac = uuid.getnode()
    # If the 8th bit of the first octet is set, getnode() returned a random value
    if (mac >> 40) & 0x1:
        return "unavailable (random fallback returned)"
    return ":".join(f"{(mac >> i) & 0xff:02x}" for i in range(40, -1, -8))


def get_public_ip():
    try:
        import requests
        r = requests.get("https://api.ipify.org?format=json", timeout=5)
        return r.json().get("ip", "unavailable")
    except ImportError:
        # Fallback to stdlib
        try:
            from urllib.request import urlopen
            with urlopen("https://api.ipify.org", timeout=5) as resp:
                return resp.read().decode().strip()
        except Exception as e:
            return f"unavailable ({e})"
    except Exception as e:
        return f"unavailable ({e})"


def get_dns_servers():
    """Parse OS configuration for DNS resolvers."""
    system = platform.system()
    servers = []

    try:
        if system == "Windows":
            out = subprocess.check_output(
                ["ipconfig", "/all"], text=True, errors="ignore"
            )
            servers = re.findall(
                r"DNS Servers[^\n]*:\s*([\d\.]+(?:\s*\n\s*[\d\.]+)*)",
                out,
            )
            # flatten multiline matches
            flat = []
            for block in servers:
                flat.extend(re.findall(r"\d+\.\d+\.\d+\.\d+", block))
            servers = flat
        else:
            # Linux / macOS
            try:
                with open("/etc/resolv.conf") as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith("nameserver"):
                            parts = line.split()
                            if len(parts) >= 2:
                                servers.append(parts[1])
            except FileNotFoundError:
                pass

            # macOS often has empty /etc/resolv.conf; try scutil
            if not servers and system == "Darwin":
                try:
                    out = subprocess.check_output(
                        ["scutil", "--dns"], text=True, errors="ignore"
                    )
                    servers = re.findall(r"nameserver\[\d+\]\s*:\s*([\d\.:a-fA-F]+)", out)
                    servers = list(dict.fromkeys(servers))  # dedupe, preserve order
                except Exception:
                    pass
    except Exception as e:
        return [f"unavailable ({e})"]

    return servers or ["(none found)"]


def get_connection_speed():
    """Run a speed test. Requires speedtest-cli."""
    try:
        import speedtest
    except ImportError:
        return None, None, None, "speedtest-cli not installed (pip install speedtest-cli)"

    try:
        print("  Running speed test (this takes ~30 seconds)...")
        st = speedtest.Speedtest()
        st.get_best_server()
        download = st.download() / 1_000_000   # bits -> Mbps
        upload = st.upload() / 1_000_000
        ping = st.results.ping
        return download, upload, ping, None
    except Exception as e:
        return None, None, None, f"speed test failed ({e})"


# ---------- main ----------

def main():
    print("\nNetwork Information Report")
    print(f"Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Platform:  {platform.system()} {platform.release()}")

    section("Host")
    hostname, fqdn, domain = get_hostname_and_domain()
    kv("Hostname:", hostname)
    kv("FQDN:", fqdn)
    kv("Domain:", domain)

    section("Addresses")
    kv("Local IP:", get_local_ip())
    kv("Public IP:", get_public_ip())
    kv("MAC address:", get_mac_address())

    section("DNS servers")
    for i, s in enumerate(get_dns_servers(), 1):
        kv(f"  #{i}", s)

    section("Connection speed")
    down, up, ping, err = get_connection_speed()
    if err:
        kv("Status:", err)
    else:
        kv("Ping:", f"{ping:.1f} ms")
        kv("Download:", f"{down:.2f} Mbps")
        kv("Upload:", f"{up:.2f} Mbps")

    print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted.")
        sys.exit(1)
