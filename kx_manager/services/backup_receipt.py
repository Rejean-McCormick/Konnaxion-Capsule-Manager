"""Strict native verified-backup receipt contract; no retry or repair side effects."""
from collections.abc import Mapping
import re

def require_verified_backup(result, instance_id, backup_class):
    if not isinstance(result, Mapping) or result.get("ok") is not True:
        # Do not stringify the raw transport response: it can contain secrets.
        raise RuntimeError("Backup not confirmed; reconcile Agent backup list and journal before any retry.")
    doc=result.get("data")
    if not isinstance(doc, Mapping):
        raise RuntimeError("Backup response lacks a native verification receipt.")
    bid=doc.get("backup_id")
    check=doc.get("verification")
    if (doc.get("instance_id")!=instance_id or doc.get("backup_class")!=backup_class
            or not isinstance(bid,str) or not re.fullmatch(re.escape(instance_id)+r"_\d{8}_\d{6}_"+re.escape(backup_class),bid)
            or doc.get("verified") is not True or doc.get("backup_status")!="verified"
            or not isinstance(check,Mapping) or check.get("accepted") is not True
            or check.get("status") not in ("PASS","WARN")
            or not isinstance(check.get("verified_at"),str) or not check["verified_at"]
            or check.get("backup_id")!=bid or check.get("instance_id")!=instance_id
            or check.get("backup_class")!=backup_class or check.get("backup_status")!="verified"):
        raise RuntimeError("Native verified backup receipt incomplete or mismatched; no mutation authorized.")
    return bid
