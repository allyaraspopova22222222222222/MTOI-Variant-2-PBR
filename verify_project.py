#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Неразрушающая проверка файлов лабораторной работы."""
from pathlib import Path
import csv, json, hashlib, sys
ROOT=Path(__file__).resolve().parent
req=lambda s:(ROOT/s).exists()
errors=[]
source=list((ROOT/'source').glob('*.png'))
maps=list((ROOT/'maps').glob('*.png'))
if len(source)!=9:errors.append(f'ожидается 9 исходников, найдено {len(source)}')
if len(maps)!=72:errors.append(f'ожидается 72 карты, найдено {len(maps)}')
if not req('Variant_2_18_PBR_Materials.blend'):errors.append('нет файла .blend')
if not req('research/metrics.csv'):errors.append('нет metrics.csv')
else:
    with open(ROOT/'research/metrics.csv',encoding='utf-8-sig') as f:
        if len(list(csv.DictReader(f)))!=9:errors.append('в metrics.csv должно быть 9 строк данных')
for s in ['build_library.py','variant2_CREATE_LIBRARY_18.py','morphology_extended.py','filter_comparison.py','requirements.txt','README.md']:
    if not req(s):errors.append('отсутствует '+s)
# Читаем манифест; не трактуем его наличие как доказательство точности рендера.
manifest=ROOT/'research/file_manifest.json'
if manifest.is_file():
    try:
        data=json.loads(manifest.read_text(encoding='utf-8'))
        for name, sha in data.get('sha256_manifest',{}).items():
            path=ROOT/'maps'/name
            if not path.is_file():errors.append('нет карты '+name)
            elif hashlib.sha256(path.read_bytes()).hexdigest()!=sha:errors.append('отличается SHA-256 '+name)
    except (OSError,ValueError,TypeError) as e:errors.append('ошибка манифеста '+str(e))
print('ИСТОЧНИКИ',len(source),'КАРТЫ',len(maps))
print('ПРОВЕРКА', 'ОШИБКИ: '+str(len(errors)) if errors else 'УСПЕШНО')
for e in errors:print(' -',e)
sys.exit(1 if errors else 0)
