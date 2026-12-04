"""Admission PNG decoding and video metadata checks only."""
import json, shutil, struct, subprocess

def check_media(asset,files,r):
    try:
        from PIL import Image
    except ImportError:
        Image=None
    errors=[];count=0
    for name,p in files.items():
        if not name.startswith('renders/') or not name.lower().endswith('.png'):continue
        count+=1
        try:
            with p.open('rb') as f:head=f.read(24)
            if head[:8]!=b'\x89PNG\r\n\x1a\n' or head[12:16]!=b'IHDR':raise ValueError('PNG 签名错误')
            width,height=struct.unpack('>II',head[16:24])
            if not min(width,height) or (name.startswith('renders/') and max(width,height)<2048):raise ValueError(f'{width}×{height}')
            if Image:
                with Image.open(p) as im:im.verify()
                with Image.open(p) as im:im.load()
        except (OSError,ValueError,struct.error) as e:errors.append(f'{name}：{e}')
    if count:r.check('MEDIA.PNG · PNG 格式及尺寸',errors,f'已检查 {count} 张图像的文件头、尺寸'+('及完整解码' if Image else '')+'：'+', '.join(n for n in files if n.lower().endswith('.png')))
    if count and not Image:r.missing('MEDIA.PNG · PNG 完整解码','安装 Pillow 后重跑')
    vp=files.get('video/turntable.mp4')
    if vp and shutil.which('ffprobe'):
        try:
            cmd=['ffprobe','-v','error','-protocol_whitelist','file,pipe','-select_streams','v:0','-show_entries',
                 'format=format_name:stream=codec_name,width,height,duration','-of','json',str(vp)]
            ps=subprocess.run(cmd,capture_output=True,timeout=60)
            if ps.returncode:raise ValueError('ffprobe 无法读取视频')
            meta=json.loads(ps.stdout);v=meta['streams'][0]
            if 'duration' not in v:
                r.missing('L118 · 时长','无法确定视频流时长')
            duration=float(v.get('duration',0))
            ok='mp4' in meta['format']['format_name'].split(',') and v['codec_name']=='h264' and v['width']>=1920 and v['height']>=1080 and ('duration' not in v or 10<=duration<=20)
            r.add('L118 · 视频编码/尺寸/时长','通过' if ok else '不符合',str(v))
        except (ValueError,IndexError,KeyError) as e:r.add('L118 · 视频','不符合',e)
        except (OSError,subprocess.TimeoutExpired) as e:r.missing('L118 · 视频',str(e))
    elif vp:r.missing('L118 · 视频','需要 ffprobe (FFmpeg)')
