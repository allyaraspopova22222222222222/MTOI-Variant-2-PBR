# -*- coding: utf-8 -*-
"""Лабораторная работа, вариант № 2.
Blender 5.2.x: создать библиотеку 18 PBR-материалов из 72 готовых карт.

Инструкция:
1. Распаковать архив полностью (variant2_CREATE_LIBRARY_18.py и папка maps рядом).
2. Blender -> Файл -> Создать -> Основной.
3. Scripting -> Text -> Open -> variant2_CREATE_LIBRARY_18.py.
4. Курсор в окне кода -> Alt+P.
5. Отдельный .blend сохранится в папку blender_output.

Скрипт ПОЛНОСТЬЮ очищает открытую сцену. Запускать только в новом файле.
"""
import bpy
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

SCRIPT_NAME = 'variant2_CREATE_LIBRARY_18.py'
ROOT_NAME = 'Variant_2_18_PBR_Blender'
ITEMS = [
 ('WOOD_01','ДРЕВЕСИНА 1'),('WOOD_02','ДРЕВЕСИНА 2'),('WOOD_03','ДРЕВЕСИНА 3'),
 ('FABRIC_01','ТКАНЬ 1'),('FABRIC_02','ТКАНЬ 2'),('FABRIC_03','ТКАНЬ 3'),
 ('STONE_01','КАМЕНЬ 1'),('STONE_02','КАМЕНЬ 2'),('STONE_03','КАМЕНЬ 3'),
]
VERSIONS = ('A','B')
SUFFIXES = ('basecolor','roughness','normal','height')


def find_root():
    """Ищем именно место открытого .py, а не непредсказуемый __file__ Blender."""
    candidates=[]
    def add(value):
        if not value:return
        try:
            p=Path(bpy.path.abspath(str(value))).expanduser()
            if p.suffix.lower()=='.py':p=p.parent
            if p.is_dir():candidates.append(p)
        except (ValueError,OSError,TypeError):pass
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='TEXT_EDITOR':continue
            for space in area.spaces:
                if space.type=='TEXT_EDITOR' and space.text and space.text.filepath:
                    if Path(space.text.filepath).name==SCRIPT_NAME:
                        add(space.text.filepath)
    for txt in bpy.data.texts:
        if txt.filepath and Path(txt.filepath).name==SCRIPT_NAME:add(txt.filepath)
    if '__file__' in globals():add(__file__)
    if bpy.data.filepath:add(Path(bpy.data.filepath).parent)
    add(Path.cwd())
    home=Path.home()
    for p in (home/'Desktop',home/'OneDrive'/'Desktop',home/'Downloads',home/'Рабочий стол'):
        add(p/ROOT_NAME)
        add(p/ROOT_NAME/ROOT_NAME)
    for p in list(candidates):
        add(p/ROOT_NAME)
    # Контроль наличия всего набора — избегаем повторения ошибок с папками.
    for folder in candidates:
        if all((folder/'maps'/f'{key}_{v}_{suffix}.png').is_file()
               for key,_ in ITEMS for v in VERSIONS for suffix in SUFFIXES):
            return folder
    raise FileNotFoundError(
        'Не найдены 72 PBR-карты. Распакуйте ВСЕ архивы в одну папку '
        'Variant_2_18_PBR_Blender, где файл '+SCRIPT_NAME+' лежит рядом с папкой maps.'
    )

ROOT=find_root()
print('ИСТОЧНИК МАТЕРИАЛОВ:',str(ROOT))
# Проверка файлов ДО удаления стартовой сцены.
missing=[str(ROOT/'maps'/f'{key}_{v}_{p}.png') for key,_ in ITEMS for v in VERSIONS for p in SUFFIXES
         if not (ROOT/'maps'/f'{key}_{v}_{p}.png').is_file()]
if missing:raise RuntimeError('Отсутствуют карты:\n'+'\n'.join(missing))

# Удаляем объекты только после успешной проверки ресурсов.
if bpy.context.object and bpy.context.object.mode!='OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.render.resolution_x=3000
scene.render.resolution_y=1800
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.film_transparent=False
try:
    scene.view_settings.view_transform='AgX'
except Exception:pass

# Списки коллекций упрощают демонстрацию преподавателю.
collections={}
def collection(name):
    c=bpy.data.collections.new(name)
    scene.collection.children.link(c)
    collections[name]=c
    return c
for name in ('ДРЕВЕСИНА','ТКАНЬ','КАМЕНЬ','Подставки','Освещение','Оформление'):
    collection(name)

def to_collection(obj,name):
    for c in list(obj.users_collection):c.objects.unlink(obj)
    collections[name].objects.link(obj)

def node_material(name,base=(.4,.5,.6,1),roughness=.7,metallic=0):
    mat=bpy.data.materials.new(name)
    if mat.node_tree is None:
        try:mat.use_nodes=True
        except Exception:pass
    nt=mat.node_tree
    if nt is None:raise RuntimeError('Blender не создал узлы материала: '+name)
    nt.nodes.clear();bsdf=nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value=base
    bsdf.inputs['Roughness'].default_value=roughness
    bsdf.inputs['Metallic'].default_value=metallic
    output=nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(bsdf.outputs['BSDF'],output.inputs['Surface'])
    return mat

PLINTH=node_material('Подставка • матовый фарфор',(.68,.74,.80,1),.62)
FLOOR=node_material('Пол • тёмный холодный серый',(.11,.16,.21,1),.84)

def load_image(path,is_color=False):
    img=bpy.data.images.load(str(path.resolve()),check_existing=True)
    if not is_color:
        try:img.colorspace_settings.name='Non-Color'
        except Exception:pass
    return img

def make_pbr(key,version):
    mat=bpy.data.materials.new(f'PBR | {key} | {version}')
    if mat.node_tree is None:
        try:mat.use_nodes=True
        except Exception:pass
    nt=mat.node_tree
    if nt is None:raise RuntimeError('Не удалось создать узлы '+mat.name)
    nt.nodes.clear();links=nt.links;nodes=nt.nodes
    out=nodes.new('ShaderNodeOutputMaterial');out.location=(720,110)
    bsdf=nodes.new('ShaderNodeBsdfPrincipled');bsdf.location=(440,110)
    links.new(bsdf.outputs['BSDF'],out.inputs['Surface'])
    try:bsdf.inputs['Metallic'].default_value=0
    except Exception:pass
    coords=nodes.new('ShaderNodeTexCoord');coords.location=(-850,70)
    uv=coords.outputs.get('UV') or coords.outputs[2]
    maps={}
    for suffix,y in [('basecolor',450),('roughness',200),('normal',-80),('height',-370)]:
        im=nodes.new('ShaderNodeTexImage')
        im.label=suffix.upper()
        im.location=(-510,y)
        im.image=load_image(ROOT/'maps'/f'{key}_{version}_{suffix}.png',suffix=='basecolor')
        im.extension='REPEAT'
        links.new(uv,im.inputs['Vector'])
        maps[suffix]=im
    links.new(maps['basecolor'].outputs['Color'],bsdf.inputs['Base Color'])
    links.new(maps['roughness'].outputs['Color'],bsdf.inputs['Roughness'])
    normal=nodes.new('ShaderNodeNormalMap');normal.location=(-220,-65)
    normal.inputs['Strength'].default_value=(.23 if key=='FABRIC_03' else .65)
    links.new(maps['normal'].outputs['Color'],normal.inputs['Color'])
    bump=nodes.new('ShaderNodeBump');bump.location=(80,-95)
    bump.inputs['Strength'].default_value=.12 if key=='FABRIC_03' else .25
    bump.inputs['Distance'].default_value=.008 if key=='FABRIC_03' else .015
    links.new(maps['height'].outputs['Color'],bump.inputs['Height'])
    links.new(normal.outputs['Normal'],bump.inputs['Normal'])
    links.new(bump.outputs['Normal'],bsdf.inputs['Normal'])
    mat['source_material']=key
    mat['variant']='A — улучшение' if version=='A' else 'B — спектральный синтез'
    mat['maps_count']=4
    return mat

pbr={(key,v):make_pbr(key,v) for key,_ in ITEMS for v in VERSIONS}

# Сцена: 3 строки по типу материала, 6 столбцов (A и B рядом для каждого типа).
xs=(-7.25,-4.65,-1.80,.80,3.65,6.25)
ys=(4.55,.45,-3.65)
objects=[]
for group in range(3):
    coll=('ДРЕВЕСИНА','ТКАНЬ','КАМЕНЬ')[group]
    for subtype in range(3):
        key,ru=ITEMS[group*3+subtype]
        for vi,version in enumerate(VERSIONS):
            x,y=xs[subtype*2+vi],ys[group]
            bpy.ops.mesh.primitive_cylinder_add(vertices=72,radius=1.11,depth=.19,location=(x,y,.13))
            stand=bpy.context.object
            stand.name=f'Подставка | {key} | {version}'
            stand.data.materials.append(PLINTH)
            to_collection(stand,'Подставки')
            bpy.ops.mesh.primitive_uv_sphere_add(segments=80,ring_count=40,radius=.95,location=(x,y,1.23))
            s=bpy.context.object
            s.name=f'{key} | {version}'
            s.data.materials.append(pbr[key,version])
            bpy.ops.object.shade_smooth()
            to_collection(s,coll)
            objects.append((s,key,version,ru))

bpy.ops.mesh.primitive_cube_add(size=2,location=(-.5,.5,-.11))
floor=bpy.context.object;floor.name='Нейтральный фон'
floor.dimensions=(19.5,17,.20)
floor.data.materials.append(FLOOR)
to_collection(floor,'Оформление')

# Мягкое студийное освещение; без обращения к world.node_tree (совместимость 5.2).
world=bpy.data.worlds.new('Фоновая среда')
world.color=(.26,.30,.35)
scene.world=world

def area(name,location,energy,size):
    data=bpy.data.lights.new(name,'AREA');data.energy=energy;data.shape='DISK';data.size=size
    light=bpy.data.objects.new(name,data)
    collections['Освещение'].objects.link(light)
    light.location=location
    target=Vector((0,.3,.3));light.rotation_euler=(target-light.location).to_track_quat('-Z','Y').to_euler()
    return light
area('Основной верхний',(-6,-1,12),1900,10)
area('Заполняющий',(8,-4,9),1300,11)
area('Контровой',(1,8,11),1600,10)

# Ортографическая камера, одинаковая дистанция для сравнения A и B.
cam_data=bpy.data.cameras.new('Обзор 18 материалов')
cam=bpy.data.objects.new('Камера 18 материалов',cam_data)
collections['Оформление'].objects.link(cam)
cam.location=(0,-21,24)
target=Vector((-.50,.4,.9))
cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
cam_data.type='ORTHO';cam_data.ortho_scale=20.8
scene.camera=cam
bpy.context.view_layer.update()

# Подписи накладываем поверх вида из камеры: вне зависимости от ракурса не перекрываются подставками.
def emission_material(name,rgb):
    mat=bpy.data.materials.new(name)
    if mat.node_tree is None:
        try:mat.use_nodes=True
        except Exception:pass
    nt=mat.node_tree;nt.nodes.clear()
    em=nt.nodes.new('ShaderNodeEmission');em.inputs['Color'].default_value=rgb
    em.inputs['Strength'].default_value=1
    out=nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(em.outputs['Emission'],out.inputs['Surface'])
    return mat
WHITE=emission_material('Надписи: светлые',(.90,.96,1,1))
MUTED=emission_material('Надписи: бледные',(.62,.74,.82,1))
DARK=emission_material('Плашки',(.045,.075,.105,1))

def get_font():
    # Используем системный шрифт; не включаем чужие файлы шрифтов в архив.
    for p in ('C:/Windows/Fonts/arial.ttf','C:/Windows/Fonts/segoeui.ttf',
              'C:/Windows/Fonts/tahoma.ttf'):
        if Path(p).is_file():
            try:return bpy.data.fonts.load(p)
            except Exception:pass
    return None
FONT=get_font()

frame=cam_data.view_frame(scene=scene)
minx,maxx=min(v.x for v in frame),max(v.x for v in frame)
miny,maxy=min(v.y for v in frame),max(v.y for v in frame)
w=maxx-minx;h=maxy-miny

def cxy(u,v):return minx+u*w,miny+v*h

def overlay_text(name,text,u,v,size,material):
    curve=bpy.data.curves.new(name,'FONT');curve.body=text
    curve.align_x='CENTER';curve.align_y='CENTER';curve.size=size
    if FONT:curve.font=FONT
    obj=bpy.data.objects.new(name,curve)
    collections['Оформление'].objects.link(obj)
    obj.parent=cam
    xx,yy=cxy(u,v);obj.location=(xx,yy,-3.0)
    curve.materials.append(material)
    return obj

def plate(name,u,v,width=.115,height=.033):
    hw=width*w*.5;hh=height*h*.5
    verts=[(-hw,-hh,0),(hw,-hh,0),(hw,hh,0),(-hw,hh,0)]
    mesh=bpy.data.meshes.new(name+' mesh');mesh.from_pydata(verts,[],[(0,1,2,3)]);mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    collections['Оформление'].objects.link(obj)
    obj.parent=cam;xx,yy=cxy(u,v);obj.location=(xx,yy,-3.10)
    obj.data.materials.append(DARK)

# Варианты A/B под каждой парой. Предполагается вывод 3000x1800.
for obj,key,version,ru in objects:
    uv=world_to_camera_view(scene,cam,obj.location)
    # Центр подписи под шаром, без перекрытия следующего ряда.
    u=float(uv.x);v=float(uv.y)-.067
    if 0.04<u<.97 and .07<v<.90:
        plate('Плашка '+key+version,u,v,width=.117,height=.033)
        short=ru.replace('ДРЕВЕСИНА','ДЕРЕВО').replace('Древесина','ДЕРЕВО').replace('Ткань','ТКАНЬ').replace('Камень','КАМЕНЬ')
        # Единообразная маркировка и удобство показа отдельных карт.
        label=(short+' · '+version).upper()
        overlay_text('Подпись '+key+version,label,u,v,.23,WHITE)

overlay_text('Главный заголовок','БИБЛИОТЕКА PBR-МАТЕРИАЛОВ / ВАРИАНТ № 2',.50,.962,.35,WHITE)
overlay_text('Подзаголовок','9 ИСХОДНЫХ ТЕКСТУР  ·  18 МАТЕРИАЛОВ  ·  72 КАРТЫ',.50,.920,.22,MUTED)
overlay_text('Нижняя легенда','A — КОРРЕКЦИЯ И БЕСШОВНАЯ ТЕКСТУРА     /     B — СПЕКТРАЛЬНЫЙ СИНТЕЗ',.50,.043,.20,MUTED)

# Сохраняем редактируемый файл, изображениями комплектуем через Pack Resources.
try:bpy.ops.file.pack_all()
except Exception as exc:print('Предупреждение при упаковке:',exc)
output=ROOT/'blender_output'
output.mkdir(exist_ok=True)
blend=output/'Variant_2_18_PBR_Materials.blend'
scene.render.filepath=str(output/'Variant_2_18_PBR_Render.png')
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
print('ГОТОВО: 18 сфер, 18 PBR-материалов, 72 карты.')
print('ФАЙЛ СЦЕНЫ:',str(blend))
print('Рендер: Numpad 0 для камеры, F12 для визуализации.')
try:
    def popup(self,context):
        self.layout.label(text='Создано: 18 материалов, 72 карты. Проект сохранён.')
        self.layout.label(text='Нажмите Numpad 0 для камеры и F12 для рендера.')
    bpy.context.window_manager.popup_menu(popup,title='Вариант 2 — библиотека готова',icon='INFO')
except Exception:pass
