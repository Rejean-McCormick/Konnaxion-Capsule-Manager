"""Host-owned policy profile validation; caller cannot change admission scope."""
STANDARD = "konnaxion-security-policy-v69-standard-compose"
REINFORCED = "konnaxion-security-policy-v69-reinforced"
DEVELOPMENT = "konnaxion-security-policy-v611-development-compose"
import re

NATIVE = {"SEC-29", "SEC-33", "SEC-43"}
DEFERRED = sorted({f"SEC-{n:02d}" for n in range(1,54)} - NATIVE)
def _digest(value):
    return isinstance(value, str) and re.fullmatch(r"sha256:[a-f0-9]{64}", value) is not None

def validate_development_subject(doc, measured):
    validate_policy_profile(doc)
    if doc.get("policy_version") == DEVELOPMENT and doc["development_acceptance"]["release_set_digest"] != measured:
        raise ValueError("development approval is not bound to the measured release")



def validate_policy_profile(doc):
    version = doc.get("policy_version")
    if version not in (STANDARD, REINFORCED, DEVELOPMENT):
        if "qualification_profile" in doc or "development_acceptance" in doc or str(version).startswith(("konnaxion-security-policy-v69", "konnaxion-security-policy-v611")):
            raise ValueError("unknown or mixed V6.9 policy profile")
        return
    if doc.get("qualification_profile") != version:
        raise ValueError("V6.9 host policy profile mismatch")
    if doc.get("require_reinforced_checks") is not (version == REINFORCED):
        raise ValueError("V6.9 host policy reinforced flag mismatch")
    if version != DEVELOPMENT:
        if "development_acceptance" in doc:
            raise ValueError("development approval on non-development policy")
        return
    approval = doc.get("development_acceptance")
    if not isinstance(approval, dict) or set(approval) != {
            "schema","instance_id","capsule_id","release_set_digest","acknowledged_deferred_ids",
            "focused_http_sha256","explicit_owner_approval"}:
        raise ValueError("missing or malformed explicit development acceptance")
    if (approval["schema"] != "kx.development-acceptance.v611"
            or not doc.get("instance_id") or not doc.get("capsule_id")
            or approval["instance_id"] != doc["instance_id"]
            or approval["capsule_id"] != doc["capsule_id"]
            or not _digest(approval["release_set_digest"])
            or not _digest(approval["focused_http_sha256"])
            or approval["acknowledged_deferred_ids"] != DEFERRED
            or approval["explicit_owner_approval"] is not True):
        raise ValueError("development acceptance subject/scope mismatch")


def transition(old, new):
    """Only a scoped policy transition; never replace identity or trust."""
    validate_policy_profile(new)
    validate_policy_profile(old)
    if new.get("policy_version") == DEVELOPMENT:
        if (old.get("policy_version") not in ("konnaxion-security-policy-v68", STANDARD)
                or old.get("require_reinforced_checks") is not False):
            raise ValueError("development transition requires existing non-reinforced V6.8 or standard policy")
        expected = dict(old, policy_version=DEVELOPMENT, qualification_profile=DEVELOPMENT,
                        development_acceptance=new["development_acceptance"])
        if new != expected:
            raise ValueError("development transition modifies identity/trust")
        return
    if old.get("policy_version") != "konnaxion-security-policy-v68" or "qualification_profile" in old:
        raise ValueError("only existing V6.8 policy may migrate")
    if old.get("require_reinforced_checks") is True and new.get("policy_version") != REINFORCED:
        raise ValueError("reinforced policy cannot be downgraded")
    expected = dict(old, policy_version=new["policy_version"],
                    qualification_profile=new["policy_version"],
                    require_reinforced_checks=new["require_reinforced_checks"])
    if new.get("policy_version") not in (STANDARD, REINFORCED) or new != expected:
        raise ValueError("policy transition modifies identity/trust")
