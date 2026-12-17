#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Неразрушающая проверка результатов расширенной морфологии варианта № 2.

Запуск: python verify_morphology.py
Не изменяет файлы, не использует Blender и не требует установки NumPy/OpenCV.
"""
from pathlib import Path
import csv
import sys

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'research' / 'morphology_extended'
KEYS = [f'{prefix}_{i:02d}' for prefix in ('WOOD', 'FABRIC', 'STONE') for i in range(1, 4)]
RADII = {0, 1, 2, 3, 5, 8, 12}
SUFFIXES = ('binary.png', 'skeleton.png', 'watershed.png', 'overlay.png', 'contours.svg')
errors = []

def rows_csv(filename):
    p = OUT / filename
    if not p.is_file():
        errors.append(f'Нет таблицы {p.relative_to(ROOT)}')
        return []
    with p.open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

morph = rows_csv('morphology_metrics.csv')
granu = rows_csv('granulometry.csv')
primary = ROOT / 'research' / 'metrics.csv'
primary_data = {}
if primary.is_file():
    with primary.open('r', encoding='utf-8-sig', newline='') as f:
        primary_data = {r['material']: r for r in csv.DictReader(f)}

if len(morph) != len(KEYS):
    errors.append(f'В morphology_metrics.csv {len(morph)} записей вместо 9')
if len(granu) != len(KEYS) * len(RADII):
    errors.append(f'В granulometry.csv {len(granu)} записей вместо 63')

by_morph = {r.get('material'): r for r in morph}
for key in KEYS:
    for suffix in SUFFIXES:
        p = OUT / f'{key}_{suffix}'
        if not p.is_file() or p.stat().st_size == 0:
            errors.append(f'Нет файла {p.relative_to(ROOT)}')
    r = by_morph.get(key)
    if r is None:
        errors.append(f'Нет измерений для {key}')
    elif key in primary_data:
        if int(r['regions']) != int(primary_data[key]['segmentation_regions']):
            errors.append(f'Расхождение количества областей: {key}')
    rr = {int(r['radius_px']) for r in granu if r.get('material') == key}
    if rr != RADII:
        errors.append(f'Не все радиусы гранулометрии: {key}')

if errors:
    print('ПРОВЕРКА РАСШИРЕННОЙ МОРФОЛОГИИ: ОШИБКИ')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('ПРОВЕРКА РАСШИРЕННОЙ МОРФОЛОГИИ: УСПЕШНО')
print('Материалов: 9; растровых изображений: 36; SVG-контуров: 9')
print('Морфологических записей: 9; точек гранулометрии: 63')
print('Число областей согласовано с основной таблицей metrics.csv')
