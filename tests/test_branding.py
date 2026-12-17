from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image
from core import branding
from scripts.import_brand_icon import import_assets
from scripts.verify_branding import ico_entries

ROOT=Path(__file__).resolve().parents[1]


class BrandingTests(unittest.TestCase):
    def test_committed_assets_match_the_generator(self):
        import hashlib, json
        from scripts.build_brand_assets import build
        manifest=json.loads((ROOT/'assets/branding/brand-manifest.json').read_text(encoding='utf-8'))
        for name,key in (('spes-mark.svg','svg_sha256'),('spes-mark.png','png_sha256'),('spes-mark.ico','ico_sha256')):
            self.assertEqual(hashlib.sha256((ROOT/'assets/branding'/name).read_bytes()).hexdigest(),manifest[key])
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(build(directory),manifest)
    def test_logo_svg_keeps_its_bytes_in_every_checkout(self):
        # core.autocrlf would otherwise rewrite the file and break the recorded hash.
        import subprocess
        if not (ROOT/'.git').exists():
            self.skipTest('git checkout gerekli')
        result=subprocess.run(['git','-C',str(ROOT),'check-attr','text','--','assets/branding/spes-mark.svg'],capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue(result.stdout.strip().endswith('text: unset'),result.stdout)
    def test_small_icon_frames_are_generated_not_downscaled(self):
        # SpeS v2 Yörünge mark: every frame is drawn from the geometry (night tile, mint rings, core).
        from scripts.build_brand_assets import ICO_SIZES,TILE_TONE,RING_TONE,CORE_TONE
        with Image.open(ROOT/'assets/branding/spes-mark.ico') as icon:
            self.assertEqual(sorted(icon.ico.sizes()),[(s,s) for s in ICO_SIZES])
            small=icon.ico.getimage((16,16)).convert('RGBA')
        tones=[[int(t[i:i+2],16) for i in (1,3,5)] for t in (TILE_TONE,RING_TONE,CORE_TONE)]
        opaque=[small.getpixel((x,y))[:3] for x in range(16) for y in range(16) if small.getpixel((x,y))[3]==255]
        self.assertTrue(opaque)
        # Every opaque pixel is a blend of the mark's own tones; no stray colours from resampling.
        def inside(pixel):
            return all(min(t[i] for t in tones)-6<=pixel[i]<=max(t[i] for t in tones)+6 for i in range(3))
        self.assertTrue(all(inside(p) for p in opaque))
        self.assertTrue(any(max(abs(a-b) for a,b in zip(p,tones[1]))<40 for p in opaque))
    def test_in_app_mark_uses_the_same_geometry(self):
        from scripts.build_brand_assets import RX,RY,ANGLE,STROKE,CORE_R
        from ui.yorunge.shell import LOGO_SYMBOL
        for fragment in (f'rx="{RX:g}"',f'ry="{RY:g}"',f'rotate({ANGLE:g} 24 24)',f'rotate({-ANGLE:g} 24 24)',
                         f'stroke-width="{STROKE:g}"',f'r="{CORE_R:g}"'):
            self.assertIn(fragment,LOGO_SYMBOL)
    def test_required_sizes_present_and_decodable(self):
        path=ROOT/'assets/branding/spes-mark.ico'
        sizes={tuple(e['size']) for e in ico_entries(path)}
        self.assertTrue({(s,s) for s in (16,32,48,128,256)}.issubset(sizes))
        with Image.open(path) as image:
            for size in sizes: self.assertEqual(image.ico.getimage(size).size,size)
    def test_brand_preferred_in_source_and_frozen_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/'assets/branding').mkdir(parents=True)
            with patch.object(branding,'asset_root',return_value=root):
                self.assertEqual(branding.application_icon(),root/'spes.ico')
                (root/'assets/branding/spes-mark.ico').touch()
                self.assertEqual(branding.application_icon(),root/'assets/branding/spes-mark.ico')
    def test_import_preserves_provided_extra_sizes_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); source=root/'source.png'; supplied=root/'source.ico'
            # 14 Ara: the retired source icons are gone; an exact PNG/ICO pair is made from the SpeS mark.
            Image.open(ROOT/'assets/branding/spes-mark.png').convert('RGBA').resize((256,256)).save(source)
            Image.open(source).save(supplied,sizes=[(s,s) for s in (16,24,32,48,64,128,256)])
            root=root/'out'
            result=import_assets(source,root,supplied)
            self.assertTrue(result['supplied_ico_preserved']); self.assertEqual(len(result['sizes']),7)
            before=(root/'spes-mark.ico').read_bytes()
            with self.assertRaises(FileExistsError): import_assets(ROOT/'spes.png',root)
            self.assertEqual((root/'spes-mark.ico').read_bytes(),before)
    def test_mismatched_ico_rejected_before_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); ico=root/'wrong.ico'; target=root/'out'
            Image.new('RGBA',(256,256),'red').save(ico,sizes=[(s,s) for s in (16,32,48,128,256)])
            with self.assertRaises(ValueError): import_assets(ROOT/'assets/branding/spes-mark.png',target,ico)
            self.assertFalse(target.exists())
    def test_gui_header_embeds_small_local_q_mark(self):
        import gui
        self.assertIn('<symbol id="spes-mark"',gui._HTML)
        self.assertIn('<div class="brand"><svg',gui._HTML)
        self.assertNotIn('fonts.googleapis.com',gui._HTML)
    @unittest.skipUnless(os.name=='nt','Windows shell-link file test')
    def test_shortcut_created_read_back_and_backed_up_before_update(self):
        import pythoncom
        from scripts.install_brand_shortcuts import deliver_link
        pythoncom.CoInitialize()
        try:
            with tempfile.TemporaryDirectory() as directory:
                root=Path(directory); exe=root/'SpeS.exe';exe.touch()
                backup=root/'backup';backup.mkdir();path=root/'SpeS.lnk'
                icon=(ROOT/'assets/branding/spes-mark.ico').resolve()
                first=deliver_link(path,backup,exe,icon)
                self.assertEqual(first['status'],'CREATED');self.assertEqual(first['after']['app_id'],branding.APP_ID)
                original=path.read_bytes();second=deliver_link(path,backup,exe,icon)
                self.assertEqual(second['status'],'UPDATED');self.assertEqual(Path(second['backup']).read_bytes(),original)
        finally: pythoncom.CoUninitialize()
    @unittest.skipUnless(os.name=='nt','Windows shell-link file test')
    def test_unrelated_shortcut_is_not_retargeted(self):
        import pythoncom
        from scripts.install_brand_shortcuts import deliver_link
        pythoncom.CoInitialize()
        try:
            with tempfile.TemporaryDirectory() as directory:
                root=Path(directory); exe=root/'SpeS.exe';exe.touch();other=root/'Other.exe';other.touch()
                backup=root/'backup';backup.mkdir();path=root/'SpeS.lnk';icon=(ROOT/'assets/branding/spes-mark.ico').resolve()
                deliver_link(path,backup,other,icon);original=path.read_bytes()
                result=deliver_link(path,backup,exe,icon)
                self.assertEqual(result['status'],'SKIPPED_UNRELATED');self.assertEqual(path.read_bytes(),original)
        finally: pythoncom.CoUninitialize()


if __name__=='__main__': unittest.main()
