"""Read-only image intake validation shared with platform evidence staging."""
from pathlib import PurePosixPath
from .errors import SubmissionError
from .image_policy import image_policy, STANDARD_VIEWS

VIEWS = STANDARD_VIEWS
SUFFIXES = {'.png': 'png', '.jpg': 'jpeg', '.jpeg': 'jpeg', '.webp': 'webp'}
MAX_DETAILS = 16
MAX_TOTAL_BYTES = 256 * 1024**2


def image_format(raw):
    """Recognize only accepted signatures; full PNG decoding remains in media checks."""
    if raw.startswith(b'\x89PNG\r\n\x1a\n'):return 'png'
    if raw.startswith(b'\xff\xd8\xff'):return 'jpeg'
    if raw[:4]==b'RIFF' and raw[8:12]==b'WEBP':return 'webp'
    return None


def select_images(archive, root, collection='complete-3d-asset'):
    policy=image_policy(collection);required=policy['required_views']
    render_root = PurePosixPath(root) / 'renders'
    views, details = {}, []
    for info in archive.infolist():
        path = PurePosixPath(info.filename)
        if info.is_dir() or not path.is_relative_to(render_root) or path.suffix.lower() not in SUFFIXES:
            continue
        relative = path.relative_to(render_root)
        if relative.stem.lower() in VIEWS:
            view = relative.stem.lower()
            if len(relative.parts) != 1 or view in views:
                raise SubmissionError('自带渲染图视角重复或目录含糊：' + view, 'invalid_submitted_images', 422)
            views[view] = info
        else:
            details.append(info)
    missing = [view for view in required if view not in views]
    if missing:
        raise SubmissionError('资产包 renders/ 缺少'+str(len(required))+'视图：' + '、'.join(missing), 'missing_submitted_images', 422)
    if policy['minimum_details'] and not any(PurePosixPath(i.filename).relative_to(render_root).as_posix()=='detail_feature.png' for i in details):
        raise SubmissionError('资产包 renders/ 缺少必需特写：detail_feature.png','missing_submitted_images',422)
    if len(details) > MAX_DETAILS:
        raise SubmissionError('细节图超过16张，请精简后提交；不会静默截断', 'submitted_image_capacity', 422)
    selected = [(v, 'view', views[v]) for v in VIEWS if v in views]
    selected += [('detail_%03d' % (i + 1), 'detail', info) for i, info in enumerate(sorted(details, key=lambda x: x.filename))]
    if sum(info.file_size for _, _, info in selected) > MAX_TOTAL_BYTES:
        raise SubmissionError('自带渲染图总大小超过256MiB', 'submitted_image_capacity', 422)
    return selected, {'view_count':len(views),'detail_count':len(details),'policy':policy['id']}


def read_image(archive, info):
    if info.file_size > 50 * 1024**2:
        raise SubmissionError('自带渲染图超过50MiB：' + info.filename, 'submitted_image_capacity', 422)
    if info.file_size <= 0:
        raise SubmissionError('自带渲染图为空：' + info.filename, 'invalid_submitted_images', 422)
    raw = archive.read(info)
    suffix = PurePosixPath(info.filename).suffix.lower()
    # Match the existing upload boundary: bounded bytes plus image signature.
    # Do not decode untrusted images in the shared server process.
    if image_format(raw) != SUFFIXES[suffix]:
        raise SubmissionError('自带渲染图格式与内容不符：' + info.filename, 'invalid_submitted_images', 422)
    return raw


def validate_images(archive, root, collection='complete-3d-asset'):
    selected, _ = select_images(archive, root, collection)
    for _, _, info in selected:
        read_image(archive, info)
