"""Image requirements only; no dataset catalogs, score keys or stage orchestration."""
from .errors import SubmissionError

LEGACY='legacy20'
STANDARD_VIEWS=('front','back','left','right','top','hero_45','fr_low','bl_low')
def image_policy(collection='complete-3d-asset'):
 if collection not in ('complete-3d-asset',LEGACY):raise SubmissionError('不支持的图片评测数据集','invalid_dataset',409)
 return {'id':'legacy20-six-detail-v1' if collection==LEGACY else 'complete3d-eight-v1',
         'required_views':STANDARD_VIEWS[:6] if collection==LEGACY else STANDARD_VIEWS,
         'minimum_details':1 if collection==LEGACY else 0}
