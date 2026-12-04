"""Filter existing YOLO outputs without changing the model or camera state."""

from detector import Detection

VEHICLE_CLASSES = frozenset({"bicycle", "car", "motorcycle", "bus", "truck"})


def select_detections(detections: list[Detection], profile: str) -> list[Detection]:
    """Keep allowed classes for a validated backend profile.

    Args:
        detections: Outputs from the existing detector.
        profile: General or vehicle. Invalid profiles produce no detections.

    Returns:
        Detections eligible for both preview annotations and event posting.
    """
    if profile == "general":
        return detections
    if profile == "vehicle":
        return [d for d in detections if d[0] in VEHICLE_CLASSES]
    return []
