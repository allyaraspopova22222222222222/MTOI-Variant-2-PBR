#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Отдельный воспроизводимый эксперимент по сравнению методов подавления шума.
Не заменяет эксперимент по PSNR/SSIM из build_library.py: здесь другое
искусственное искажение (только гауссов шум), тестируется 3 образца.
"""
from pathlib import Path
import csv
import cv2, numpy as np
from PIL import Image
from skimage.metrics import peak_signal_noise_ratio,structural_similarity
from build_library import load_rgb
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'research'/'filter_comparison';OUT.mkdir(parents=True,exist_ok=True)
SAMPLES=('WOOD_02','FABRIC_01','STONE_01')

def perona_malik(arr,iters=10,kappa=.075,dt=.18):
    u=arr.astype(np.float32).copy()
    for _ in range(iters):
        n=np.zeros_like(u);n[1:]=u[:-1]-u[1:]
        s=np.zeros_like(u);s[:-1]=u[1:]-u[:-1]
        w=np.zeros_like(u);w[:,1:]=u[:,:-1]-u[:,1:]
        e=np.zeros_like(u);e[:,:-1]=u[:,1:]-u[:,:-1]
        u+=dt*(n*np.exp(-(n/kappa)**2)+s*np.exp(-(s/kappa)**2)+w*np.exp(-(w/kappa)**2)+e*np.exp(-(e/kappa)**2))
    return np.clip(u,0,1)

def metrics(ref,img):
    return (round(float(peak_signal_noise_ratio(ref,img,data_range=1)),3),
            round(float(structural_similarity(ref,img,data_range=1,channel_axis=2)),5))

def save(arr,p): Image.fromarray(np.uint8(np.clip(arr*255+.5,0,255))).save(p)

def main():
    rows=[]
    for k,key in enumerate(SAMPLES):
        clean=load_rgb(ROOT/'source'/f'{key}.png');rng=np.random.default_rng(501+k)
        noisy=np.clip(clean+rng.normal(0,.025,clean.shape),0,1).astype(np.float32)
        noisy_uint=np.uint8(noisy*255+.5)
        variants={
          'С шумом':noisy,
          'Гауссов фильтр':cv2.GaussianBlur(noisy,(5,5),1.0),
          'Медианный фильтр':cv2.medianBlur(noisy_uint,3).astype(np.float32)/255,
          'Билатеральный фильтр':cv2.bilateralFilter(noisy_uint,5,17,3).astype(np.float32)/255,
          'Диффузия Пероны-Малика':perona_malik(noisy,10,.075,.18),
        }
        for name,img in variants.items():
            p,s=metrics(clean,img);rows.append(dict(material=key,filter=name,psnr_db=p,ssim=s))
            if name in ('С шумом','Билатеральный фильтр','Диффузия Пероны-Малика'):
                save(img,OUT/f'{key}_{"noisy" if name=="С шумом" else "bilateral" if name=="Билатеральный фильтр" else "anisotropic"}.png')
    with open(OUT/'filter_metrics.csv','w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    print('Saved',len(rows),'records to',OUT)
if __name__=='__main__':main()
