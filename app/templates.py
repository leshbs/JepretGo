"""Template contoh versi tetap; pengaturan visual menyusul pada tahap 5."""
import json
from contextlib import closing
from pathlib import Path

from PIL import Image, ImageDraw

from app.database import connect, get_setting, set_setting

DEFAULT_TEMPLATE = 'example-4x6-v1'


def ensure_default(db_path: Path, data_dir: Path, output_folder: str = '') -> None:
    with closing(connect(db_path)) as db:
        exists = db.execute('SELECT 1 FROM template_versions WHERE id=?', (DEFAULT_TEMPLATE,)).fetchone()
        if not exists:
            folder = data_dir / 'templates' / DEFAULT_TEMPLATE
            folder.mkdir(parents=True, exist_ok=True)
            frame_path = folder / 'frame.png'
            if frame_path.exists():
                raise FileExistsError('Frame contoh sudah ada tanpa data template; tidak akan ditimpa')
            image = Image.new('RGBA', (1200, 1800), (0, 0, 0, 0))
            draw = ImageDraw.Draw(image)
            draw.rectangle((0, 0, 1199, 1799), outline=(36, 61, 84, 255), width=40)
            draw.rectangle((40, 40, 1159, 1759), outline=(224, 186, 113, 255), width=12)
            tmp = folder / 'frame.tmp'
            image.save(tmp, format='PNG')
            tmp.replace(frame_path)
            config = {'name': 'Contoh 4 × 6', 'width': 1200, 'height': 1800, 'dpi': 300,
                      'frame_path': str(frame_path), 'photo_area': [52, 52, 1096, 1696],
                      'fit': 'cover', 'layer': 'frame_front', 'background': [255, 255, 255], 'quality': 95}
            with db:
                db.execute('INSERT INTO template_versions(id,config_json) VALUES(?,?)', (DEFAULT_TEMPLATE, json.dumps(config)))
        with db:
            if not get_setting(db, 'active_template'):
                set_setting(db, 'active_template', DEFAULT_TEMPLATE)
            if output_folder and not get_setting(db, 'output_folder'):
                set_setting(db, 'output_folder', output_folder)
            # Existing stage-2 jobs had no template to snapshot. Assign the example once.
            db.execute('UPDATE jobs SET template_version=? WHERE template_version IS NULL', (DEFAULT_TEMPLATE,))
            db.execute("UPDATE jobs SET output_dir_snapshot=? WHERE output_dir_snapshot IS NULL", (output_folder or str(data_dir / 'output'),))
