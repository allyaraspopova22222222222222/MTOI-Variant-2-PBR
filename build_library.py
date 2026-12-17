#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Вариант №2: 9 выбранных образцов, улучшение A, спектральный синтез B,
72 PBR-карты и проверяемые показатели. Запуск: python build_library.py.

Для вариантов A и B используются изображения, переданные пользователем.
PSNR/SSIM вычисляются только в отдельном контролируемом опыте с искусственно
внесёнными искажениями (исходное изображение — эталон).
Normal / Roughness / Height — оценочные карты по изображению, НЕ измерения рельефа.
"""
from __future__ import annotations
import csv, json, math, hashlib
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
from skimage.metrics import peak_signal_noise_ratio, structural_similarity
from skimage import morphology, measure

ROOT=Path(__file__).resolve().parent
SIZE=640
SEEDS={
 'WOOD_01':3101,'WOOD_02':3102,'WOOD_03':3103,
 'FABRIC_01':3201,'FABRIC_02':3202,'FABRIC_03':3203,
 'STONE_01':3301,'STONE_02':3302,'STONE_03':3303,
}
ITEMS=[
 ('WOOD_01','Древесина 1: тёплая'),('WOOD_02','Древесина 2: тёмная'),('WOOD_03','Древесина 3: светлая'),
 ('FABRIC_01','Ткань 1: оливковая'),('FABRIC_02','Ткань 2: белая фактурная'),('FABRIC_03','Ткань 3: розовый атлас'),
 ('STONE_01','Камень 1: чёрный мрамор'),('STONE_02','Камень 2: белый мрамор'),('STONE_03','Камень 3: серый камень'),
]
for d in ('source','maps','research','preview'):(ROOT/d).mkdir(exist_ok=True)

def save_color(path,img):
    Image.fromarray(np.uint8(np.clip(img*255+.5,0,255)), 'RGB').save(path, optimize=True)
def save_gray(path,img):
    Image.fromarray(np.uint8(np.clip(img*255+.5,0,255)), 'L').save(path,optimize=True)
def load_rgb(path):
    im=Image.open(path).convert('RGB')
    return np.asarray(im.resize((SIZE,SIZE),Image.Resampling.LANCZOS),dtype=np.float32)/255

def lab_light(rgb):
    u8=np.uint8(np.clip(rgb*255+.5,0,255))
    lab=cv2.cvtColor(u8,cv2.COLOR_RGB2LAB)
    return lab,lab[:,:,0].astype(np.float32)/255

def homomorphic(L, low=.86, high=1.06, cutoff=31):
    H,W=L.shape
    F=np.fft.fftshift(np.fft.fft2(np.log(np.maximum(L,.008))))
    fy=np.fft.fftshift(np.fft.fftfreq(H))*H
    fx=np.fft.fftshift(np.fft.fftfreq(W))*W
    R2=fy[:,None]**2 + fx[None,:]**2
    response=low+(high-low)*(1-np.exp(-R2/(2*cutoff*cutoff)))
    x=np.exp(np.fft.ifft2(np.fft.ifftshift(F*response)).real).astype(np.float32)
    x*=float(np.mean(L))/(float(np.mean(x))+1e-6)
    return np.clip(x,0,1)

def improve(rgb,key):
    src=np.uint8(np.clip(rgb*255+.5,0,255))
    # Билатеральная фильтрация снижает мелкий шум, сохраняет крупные переходы.
    den=cv2.bilateralFilter(src,5,17,3)
    lab=cv2.cvtColor(den,cv2.COLOR_RGB2LAB)
    L=lab[:,:,0].astype(np.float32)/255
    h=homomorphic(L)
    # Небольшая адаптивная коррекция: сохраняем узнаваемую структуру и цвет.
    clahe=cv2.createCLAHE(clipLimit=1.28,tileGridSize=(8,8))
    cl=clahe.apply(np.uint8(np.clip(h*255,0,255))).astype(np.float32)/255
    outL=np.clip(.80*h+.20*cl,0,1)
    lab[:,:,0]=np.uint8(outL*255+.5)
    corrected=cv2.cvtColor(lab,cv2.COLOR_LAB2RGB).astype(np.float32)/255
    # Ткань с атласным блеском и белая фактура особенно чувствительны к коррекции.
    strength=.60 if key in ('FABRIC_02','FABRIC_03') else .78
    if key=='WOOD_02': strength=.68
    return np.clip(strength*corrected+(1-strength)*rgb,0,1).astype(np.float32)

def periodize_chan(u):
    H,W=u.shape
    v=np.zeros((H,W),np.float64)
    d0=u[0,:]-u[-1,:];d1=u[:,0]-u[:,-1]
    v[0,:]+=d0;v[-1,:]-=d0
    v[:,0]+=d1;v[:,-1]-=d1
    ky=np.arange(H);kx=np.arange(W)
    den=2*np.cos(2*np.pi*ky[:,None]/H)+2*np.cos(2*np.pi*kx[None,:]/W)-4
    den[0,0]=1
    F=np.fft.fft2(v)/den;F[0,0]=0
    return (u-np.fft.ifft2(F).real).astype(np.float32)

def edge_lock(img,band=36):
    out=np.array(img,dtype=np.float32,copy=True)
    for axis in (1,0):
        n=out.shape[axis]
        for k in range(min(band,n//2)):
            alpha=float(np.cos((k/max(1,band-1))*np.pi/2)**2)
            if axis==1:
                diff=(out[:,k,...]-out[:,n-1-k,...])*.5*alpha
                out[:,k,...]-=diff;out[:,n-1-k,...]+=diff
            else:
                diff=(out[k,...]-out[n-1-k,...])*.5*alpha
                out[k,...]-=diff;out[n-1-k,...]+=diff
    return out

def seamless(rgb):
    p=np.stack([periodize_chan(rgb[:,:,i]) for i in range(3)],axis=-1)
    return np.clip(edge_lock(p,band=52),0,1).astype(np.float32)

def spectral_synthesis(tile,seed,iterations=18,key=''):
    """IAAFT: амплитуды ДПФ и гистограмма яркости, новое расположение деталей.
    B может быть визуально хуже A: это синтез, а не универсальное улучшение.
    """
    # IAAFT применяем к L* в CIE Lab. Это сохраняет заданную цветовую гамму,
    # в частности розовый оттенок атласа при сильных светотеневых перепадах.
    lab=cv2.cvtColor(np.uint8(tile*255+.5),cv2.COLOR_RGB2LAB)
    gray=lab[:,:,0].astype(np.float32)/255.
    amplitude=np.abs(np.fft.fft2(gray))
    sorted_intensity=np.sort(gray.ravel())
    rng=np.random.default_rng(seed)
    v=rng.permutation(gray.ravel()).reshape(gray.shape).astype(np.float32)
    for _ in range(iterations):
        F=np.fft.fft2(v)
        reconstructed=np.fft.ifft2(amplitude*F/np.maximum(np.abs(F),1e-10)).real
        rank_order=np.argsort(reconstructed.ravel())
        ordered=np.empty(gray.size,np.float32)
        ordered[rank_order]=sorted_intensity
        v=ordered.reshape(gray.shape)
    if key=='FABRIC_03':
        # Атлас: часть исходных мягких складок оставляем, чтобы ткань не
        # превращалась в произвольное пятнистое изображение.
        v=.70*v+.30*gray
    outlab=lab.copy()
    outlab[:,:,0]=np.uint8(np.clip(v*255,0,255))
    # Слабые локальные цветовые вариации + средняя хроматичность.
    for ch in (1,2):
        chroma=lab[:,:,ch].astype(np.float32)
        smoothed=ndi.gaussian_filter(chroma,sigma=12,mode='wrap')
        outlab[:,:,ch]=np.uint8(np.clip(.70*np.median(chroma)+.30*smoothed,0,255))
    rgb=cv2.cvtColor(outlab,cv2.COLOR_LAB2RGB).astype(np.float32)/255
    return seamless(rgb)

def make_maps(tile,key):
    _,L=lab_light(tile)
    # Высота: локальный высокочастотный рисунок, а не физические замеры.
    smooth=ndi.gaussian_filter(L, sigma=10,mode='wrap')
    detail=L-smooth
    denom=max(float(np.std(detail)),.02)
    height=np.clip(.5+detail/(5.2*denom),.07,.93)
    if key=='FABRIC_03': height=np.clip(.5+(height-.5)*.28,0,1)
    height=edge_lock(ndi.gaussian_filter(height,.7,mode='wrap'),band=20)
    dy=(np.roll(height,-1,0)-np.roll(height,1,0))*.5
    dx=(np.roll(height,-1,1)-np.roll(height,1,1))*.5
    mult=3.8 if key.startswith('WOOD') else 5.0 if key.startswith('STONE') else 3.1
    if key=='FABRIC_03': mult=.55
    nx=-mult*dx; ny=-mult*dy; nz=np.ones_like(nx)
    mag=np.sqrt(nx*nx+ny*ny+nz*nz)
    normal=np.stack([nx/mag,ny/mag,nz/mag],-1)*.5+.5
    normal=edge_lock(normal,band=20)
    normal=(normal-.5)*2
    normal=normal/np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),1e-7)
    normal=normal*.5+.5
    rough_base={'WOOD_01':.62,'WOOD_02':.64,'WOOD_03':.60,
                'FABRIC_01':.86,'FABRIC_02':.92,'FABRIC_03':.24,
                'STONE_01':.40,'STONE_02':.41,'STONE_03':.80}[key]
    texture=ndi.gaussian_filter(np.abs(detail),2,mode='wrap')
    rough=np.clip(rough_base+.055*(texture-float(np.mean(texture)))/(float(np.std(texture))+1e-5), .12, .97)
    rough=edge_lock(rough,band=20)
    return np.clip(height,0,1),np.clip(normal,0,1),np.clip(rough,0,1)

def spectral(img):
    gray=cv2.cvtColor(np.uint8(img*255+.5),cv2.COLOR_RGB2GRAY).astype(np.float64)/255
    F=np.fft.fftshift(np.fft.fft2(gray-gray.mean()))
    amp=np.abs(F);amp2=amp**2
    H,W=gray.shape
    gy,gx=np.indices(gray.shape);r=np.hypot((gy-H//2)/H,(gx-W//2)/W)
    s=amp2.sum()+1e-15
    e=[float(amp2[r<.03].sum()/s),float(amp2[(r>=.03)&(r<.2)].sum()/s),float(amp2[r>=.2].sum()/s)]
    return np.log1p(amp),e

def seam_score(img):
    x=img.astype(np.float64)
    return float(.5*(np.abs(x[0]-x[-1]).mean()+np.abs(x[:,0]-x[:,-1]).mean()))

def damage(rgb,seed):
    rng=np.random.default_rng(seed)
    Y,X=np.mgrid[0:SIZE,0:SIZE]
    illumination=.70+.23*(X/SIZE)+.09*(Y/SIZE)-.13*np.exp(-(((X/SIZE)-.25)**2+((Y/SIZE)-.73)**2)/.035)
    return np.clip(rgb*illumination[...,None]+rng.normal(0,.018,rgb.shape),0,1).astype(np.float32)

def psnr_ssim(a,b):
    x=np.uint8(np.clip(a*255+.5,0,255))
    y=np.uint8(np.clip(b*255+.5,0,255))
    return round(float(peak_signal_noise_ratio(x,y,data_range=255)),3),round(float(structural_similarity(x,y,data_range=255,channel_axis=2)),5)

def segment_mask(rgb):
    gray=cv2.cvtColor(np.uint8(rgb*255+.5),cv2.COLOR_RGB2GRAY)
    top=cv2.morphologyEx(gray,cv2.MORPH_TOPHAT,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(13,13)))
    threshold=np.percentile(top,76)
    mask=top>threshold
    mask=morphology.opening(mask,morphology.disk(1))
    mask=morphology.closing(mask,morphology.disk(2))
    mask=morphology.remove_small_objects(mask,max_size=14)
    labels=measure.label(mask)
    areas=[p.area for p in measure.regionprops(labels)]
    return mask,len(areas),float(np.mean(areas)) if areas else 0

def loadfont(size):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf','C:/Windows/Fonts/arial.ttf'):
        if Path(p).is_file():return ImageFont.truetype(p,size)
    return ImageFont.load_default()

def montage(items, keys, filename, size=235):
    cw=size+24; ch=size+58; pad=30
    out=Image.new('RGB',(6*cw+pad,3*ch+pad),(24,34,44))
    draw=ImageDraw.Draw(out);font=loadfont(18)
    for r in range(3):
        for k in range(3):
            key=keys[r*3+k]
            for v in ('A','B'):
                col=k*2+(v=='B')
                fp=ROOT/'maps'/f'{key}_{v}_basecolor.png'
                im=Image.open(fp).convert('RGB').resize((size,size),Image.Resampling.LANCZOS)
                x=pad+col*cw;y=pad+r*ch
                out.paste(im,(x,y))
                draw.text((x,y+size+8),f'{key}  {v}',font=font,fill=(228,236,244))
    out.save(ROOT/'preview'/filename,quality=89)

def make_fft_summary(key,source,A,B):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,3,figsize=(10,5.8))
    for k,img in enumerate((source,A,B)):
        axes[0,k].imshow(img);axes[0,k].axis('off');axes[0,k].set_title(['Source','A / filtered + tiled','B / spectral synthesis'][k])
        spec,ener=spectral(img)
        axes[1,k].imshow(spec,cmap='magma');axes[1,k].axis('off');axes[1,k].set_title('2D FFT log amplitude')
    fig.suptitle(key+' / spectral analysis',fontweight='bold');fig.tight_layout()
    fig.savefig(ROOT/'research'/f'{key}_FFT.png',dpi=105)
    plt.close(fig)

def main():
    rows=[]
    for key,title in ITEMS:
        path=ROOT/'source'/f'{key}.png'
        if not path.is_file():raise FileNotFoundError('Отсутствует исходная текстура: '+str(path))
        img=load_rgb(path)
        improved=improve(img,key)
        approved=(key.endswith('_01') and
                  all((ROOT/'maps'/f'{key}_{v}_{p}.png').is_file()
                      for v in ('A','B') for p in ('basecolor','normal','roughness','height')))
        if approved:
            # Для трёх первых образцов оставляем ранее утверждённые материалы.
            A=load_rgb(ROOT/'maps'/f'{key}_A_basecolor.png')
            B=load_rgb(ROOT/'maps'/f'{key}_B_basecolor.png')
        else:
            A=seamless(improved)
            B=spectral_synthesis(A,SEEDS[key],iterations=18,key=key)
            for variant,tex in (('A',A),('B',B)):
                h,n,r=make_maps(tex,key)
                for postfix,data in [('basecolor',tex),('normal',n)]:
                    save_color(ROOT/'maps'/f'{key}_{variant}_{postfix}.png',data)
                for postfix,data in [('height',h),('roughness',r)]:
                    save_gray(ROOT/'maps'/f'{key}_{variant}_{postfix}.png',data)
        distorted=damage(img,SEEDS[key])
        restored=improve(distorted,key)
        p0,s0=psnr_ssim(img,distorted);p1,s1=psnr_ssim(img,restored)
        mask,regions,mean_area=segment_mask(A)
        save_gray(ROOT/'research'/f'{key}_morphology_mask.png',mask.astype(np.float32))
        _,source_spectral=spectral(img);_,specA=spectral(A);_,specB=spectral(B)
        row=dict(material=key,description=title,source_width=Image.open(path).width,source_height=Image.open(path).height,
                 controlled_psnr_damaged=p0,controlled_psnr_restored=p1,
                 controlled_ssim_damaged=s0,controlled_ssim_restored=s1,
                 seam_source=round(seam_score(img),6),seam_A=round(seam_score(A),6),seam_B=round(seam_score(B),6),
                 segmentation_regions=regions,segmentation_mean_area=round(mean_area,2),
                 spectral_source_low=round(source_spectral[0],5),spectral_A_low=round(specA[0],5),spectral_B_low=round(specB[0],5),
                 spectral_A_mid=round(specA[1],5),spectral_B_mid=round(specB[1],5),
                 spectral_A_high=round(specA[2],5),spectral_B_high=round(specB[2],5))
        rows.append(row)
        make_fft_summary(key,img,A,B)
        print('OK',key,'PSNR damaged->restored',p0,p1,'seams',row['seam_A'],row['seam_B'],flush=True)
    with open(ROOT/'research'/'metrics.csv','w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    with open(ROOT/'research'/'metrics.json','w',encoding='utf-8') as f:json.dump(rows,f,ensure_ascii=False,indent=2)
    keys=[x[0] for x in ITEMS]
    montage(ITEMS,keys,'18_materials_preview.jpg')
    check={"materials":len(rows)*2,"maps":len(list((ROOT/'maps').glob('*.png'))),"sources":len(list((ROOT/'source').glob('*.png'))),"sha256_manifest":{}}
    for p in sorted((ROOT/'maps').glob('*.png')):
        check['sha256_manifest'][p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
    with open(ROOT/'research'/'file_manifest.json','w',encoding='utf-8') as f:json.dump(check,f,ensure_ascii=False,indent=2)
    assert check['materials']==18 and check['maps']==72 and check['sources']==9,check
    print('FINISHED: 9 source textures, 18 materials, 72 PBR maps',flush=True)

if __name__=='__main__':main()
