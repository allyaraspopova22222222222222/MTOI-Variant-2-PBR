from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parent
keys=[f'{category}_{i:02}' for category in ('WOOD','FABRIC','STONE') for i in range(1,4)]
for key in keys:
    assert (root/'source'/f'{key}.png').is_file(),key
    for variant in ('A','B'):
        for suffix in ('basecolor','roughness','normal','height'):
            f=root/'maps'/f'{key}_{variant}_{suffix}.png'
            assert f.is_file(),str(f)
            with Image.open(f) as im:
                assert im.size[0]>=512 and im.size[1]>=512,(str(f),im.size)
                assert im.mode==('L' if suffix in ('roughness','height') else 'RGB'),(str(f),im.mode)
print('ПРОВЕРКА ПРОЙДЕНА: 9 источников; 18 материалов; 72 корректных PBR-карты.')
