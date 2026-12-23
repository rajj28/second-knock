"""Which parcels the agent handles, and which stay with the desk as the control group."""
import hashlib


def arm_for(awb: str, rollout_percent: int) -> str:
    """Fixed by the AWB, so a parcel never changes sides and nobody can pick the easy ones."""
    bucket = int(hashlib.sha256(awb.encode()).hexdigest(), 16) % 100
    return "agent" if bucket < rollout_percent else "control"
