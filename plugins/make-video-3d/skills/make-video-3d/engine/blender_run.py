# render3d.mjs 가 부른다:  blender -b --factory-startup -P blender_run.py -- '<설정 JSON>'
# 장면 파일(scene.py)은 build(bpy, cfg) 하나를 둔다 — 물체·빛·카메라를 만들고 1..cfg["frames"] 에 키프레임을 건다.
import bpy, sys, json, os, importlib.util

cfg = json.loads(sys.argv[sys.argv.index('--') + 1])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = cfg['width'], cfg['height'], 100
sc.render.fps = cfg['fps']
sc.frame_start, sc.frame_end = 1, cfg['frames']

spec = importlib.util.spec_from_file_location('scene', cfg['scene'])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
mod.build(bpy, cfg)
sc = bpy.context.scene  # build 가 .blend 를 열었으면 장면이 바뀐다
if sc.camera is None:
    raise SystemExit('Error: 장면에 카메라가 없다 — build() 에서 scene.camera 를 정한다')

if cfg['engine'] == 'cycles':
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = cfg.get('samples', 64)
    sc.cycles.use_denoising = True
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL' if sys.platform == 'darwin' else 'NONE'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    sc.cycles.device = 'GPU' if prefs.compute_device_type != 'NONE' else 'CPU'
else:
    sc.render.engine = 'BLENDER_EEVEE'

sc.render.image_settings.file_format = 'PNG'
if cfg.get('still'):
    sc.frame_set(max(1, min(cfg['frames'], round(cfg['still']['t'] * cfg['fps']) + 1)))
    sc.render.filepath = cfg['still']['file']
    bpy.ops.render.render(write_still=True)
else:
    sc.render.filepath = os.path.join(cfg['tmp'], '#####')  # 00001.png …
    sc.render.use_file_extension = True
    bpy.ops.render.render(animation=True)
