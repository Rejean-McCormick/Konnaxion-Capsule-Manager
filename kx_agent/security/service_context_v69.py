"""Reproduce the running service's supplementary group, not account defaults.

Do not modify users, groups, docker socket or the systemd service.
"""
def service_prefix(properties, status, uid, gid, docker_gid, socket_uid, socket_gid, socket_mode):
    if (properties.get("User") != "kx-agent" or properties.get("Group") != "kx-agent"
            or properties.get("SupplementaryGroups", "").split() != ["docker"]
            or not properties.get("MainPID", "").isdigit() or int(properties["MainPID"]) <= 0):
        raise ValueError("Unexpected service identity")
    rows = dict(line.split(":", 1) for line in status.splitlines() if ":" in line)
    if ([int(i) for i in rows.get("Uid", "").split()] != [uid]*4
            or [int(i) for i in rows.get("Gid", "").split()] != [gid]*4
            or set(map(int, rows.get("Groups", "").split())) != {gid, docker_gid}
            or (socket_uid, socket_gid, socket_mode) != (0, docker_gid, 0o660)):
        raise ValueError("Service credentials or Docker socket differ")
    return ["runuser", "-u", "kx-agent", "-g", "kx-agent", "-G", "docker", "--"]
