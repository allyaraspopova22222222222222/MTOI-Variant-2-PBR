#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Дополнение к лабораторной работе, вариант 2.

Измеряет морфологические признаки всех 9 фактур на тех же 640x640
масках, что генерирует build_library.py. Исходные карты и .blend НЕ меняет.
Запуск: python morphology_extended.py
Зависимости: requirements.txt.

Контуры SVG визуализируют границы выделенных областей. Это 2D-векторы,
а не автоматически полученные точные CAD-профили физических объектов.
Метрики IoU/Dice без независимой эталонной разметки не вычисляются.
"""
from pathlib import Path
import csv, math, json
import cv2, numpy as np
from scipy import ndimage as ndi
from skimage import morphology, measure, segmentation, feature
from PIL import Image, ImageDraw, ImageFont
from build_library import ITEMS, load_rgb, segment_mask

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'research'/'morphology_extended'
OUT.mkdir(parents=True,exist_ok=True)
RADII=[0,1,2,3,5,8,12]


def save_bool(image, path):
    Image.fromarray(np.uint8(image)*255).save(path)


def save_overlay(rgb, mask, skel, path):
    a=np.uint8(np.clip(rgb*255+0.5,0,255)).copy()
    a[mask]=np.uint8(0.55*a[mask]+np.array([45,205,95])*.45)
    a[skel]=[242,70,57]
    Image.fromarray(a).save(path)


def segment_regions(mask):
    """Водораздел с локальными максимумами карты расстояний."""
    d=ndi.distance_transform_edt(mask)
    peaks=feature.peak_local_max(d,min_distance=12,threshold_abs=1.7,labels=mask,exclude_border=False)
    marker=np.zeros(mask.shape,dtype=np.int32)
    if len(peaks):marker[peaks[:,0],peaks[:,1]]=np.arange(1,len(peaks)+1)
    if marker.max()==0:return measure.label(mask)
    return segmentation.watershed(-d,marker,mask=mask)


def export_contours(mask, path):
    cs,_=cv2.findContours(np.uint8(mask)*255,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    paths=[]
    for c in cs:
        # Исключаем шумовые контура из отображения и ограничиваем число точек.
        if cv2.contourArea(c)<24:continue
        approx=cv2.approxPolyDP(c,1.5,True)
        if len(approx)<3:continue
        pts=[tuple(map(int,p[0])) for p in approx]
        paths.append('M '+' L '.join(f'{x},{y}' for x,y in pts)+' Z')
    with open(path,'w',encoding='utf-8') as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 640" width="640" height="640">\n')
        f.write('<rect width="640" height="640" fill="white"/>\n')
        for p in paths:f.write('<path d="'+p+'" fill="none" stroke="#102d36" stroke-width="1.25"/>\n')
        f.write('</svg>\n')
    return len(paths)


def main():
    rows=[];granu=[]
    for key,description in ITEMS:
        rgb=load_rgb(ROOT/'maps'/f'{key}_A_basecolor.png')
        mask,count,mean_area=segment_mask(rgb)
        skeleton=morphology.skeletonize(mask)
        labels=segment_regions(mask)
        props=measure.regionprops(measure.label(mask))
        perims=np.array([p.perimeter for p in props if p.perimeter>0],np.float64)
        compacts=np.array([4*math.pi*p.area/(p.perimeter**2) for p in props if p.perimeter>0],np.float64)
        angles=np.array([np.rad2deg(p.orientation) for p in props if p.axis_major_length>1],np.float64)
        # Ориентация сильно зависит от неоднозначной формы округлых областей.
        total=int(mask.sum())
        areas=[]
        for radius in RADII:
            if radius==0:remaining=total
            else:remaining=int(morphology.opening(mask,morphology.disk(radius)).sum())
            areas.append(remaining)
            granu.append({'material':key,'radius_px':radius,'remaining_area_px':remaining,
                          'remaining_fraction':round(remaining/max(1,total),5)})
        save_bool(mask,OUT/f'{key}_binary.png')
        save_bool(skeleton,OUT/f'{key}_skeleton.png')
        pal=np.zeros((*labels.shape,3),dtype=np.uint8)
        # Детерминированная раскраска маркеров, не представляющая физическую семантику объектов.
        active=labels>0
        pal[active,0]=(labels[active]*37)%209+30
        pal[active,1]=(labels[active]*73)%177+45
        pal[active,2]=(labels[active]*61)%160+70
        Image.fromarray(pal).save(OUT/f'{key}_watershed.png')
        save_overlay(rgb,mask,skeleton,OUT/f'{key}_overlay.png')
        vector_num=export_contours(mask,OUT/f'{key}_contours.svg')
        row={'material':key,'description':description,'regions':count,
             'mean_area_px':round(mean_area,2),'mask_area_px':total,
             'skeleton_length_px':int(skeleton.sum()),
             'mean_perimeter_px':round(float(np.mean(perims)),2) if len(perims) else 0,
             'mean_compactness':round(float(np.mean(compacts)),4) if len(compacts) else 0,
             'mean_orientation_degrees':round(float(np.mean(angles)),2) if len(angles) else 0,
             'watershed_segments':int(labels.max()),
             'svg_contours':vector_num,
             'granulometry_remaining_radius_5':round(areas[4]/max(total,1),4)}
        rows.append(row)
        print(key, 'regions',count,'watershed',labels.max(),'skeleton px',row['skeleton_length_px'])
    with open(OUT/'morphology_metrics.csv','w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    with open(OUT/'granulometry.csv','w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=granu[0].keys());w.writeheader();w.writerows(granu)
    with open(OUT/'parameters.json','w',encoding='utf-8') as f:
        json.dump({'source':'maps/*_A_basecolor.png (формируемые из source/*.png)','resize':'640 x 640 Lanczos','mask':'build_library.segment_mask',
                   'granulometry_radius_px':RADII,'watershed_min_distance_px':12,
                   'watershed_threshold_abs_px':1.7,'ground_truth_masks':False,
                   'note':'IoU/Dice отсутствуют, поскольку независимые эталонные маски не предоставлены'},
                  f,indent=2,ensure_ascii=False)
    print('Results:', OUT)

if __name__=='__main__':main()
