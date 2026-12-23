"""Read the first photo from a Facebook story in attachment order."""

class FirstPhotoUnavailable(ValueError):
    """Facebook did not expose the first attached photo."""


def first_attached_photo(attachments):
    if isinstance(attachments, list):
        for item in attachments:
            if photo := first_attached_photo(item):
                return photo
        return None
    if not isinstance(attachments, dict):
        return None

    media = attachments.get("media")
    target = attachments.get("target")
    media = media if isinstance(media, dict) else {}
    target = target if isinstance(target, dict) else {}
    kind = media.get("__typename") or target.get("__typename") or attachments.get("__typename")
    if kind in {"Video", "Reel", "Link", "ExternalUrl", "User", "Page"}:
        return None
    styles = attachments.get("styles")
    styled_attachment = styles.get("attachment") if isinstance(styles, dict) else None
    if isinstance(styled_attachment, dict):
        # The album renderer includes photo URLs in the gallery order. The
        # outer attachment can expose the same children as ID-only stubs.
        for key in ("all_subattachments", "subattachments"):
            if photo := first_attached_photo(styled_attachment.get(key)):
                return photo
    for key in ("all_subattachments", "subattachments", "nodes", "edges", "node", "styles", "attachment"):
        if photo := first_attached_photo(attachments.get(key)):
            return photo
    if kind == "Photo":
        for source in (media, target, attachments):
            for key in ("large_image", "photo_image", "viewer_image", "image"):
                image = source.get(key)
                if isinstance(image, dict) and isinstance(image.get("uri"), str):
                    return image["uri"]
        raise FirstPhotoUnavailable("Ảnh đầu tiên không có URL tải.")
    if media:
        raise FirstPhotoUnavailable("Không xác định được loại tệp đính kèm đầu tiên.")
    return None
