"""Assemble a redistributable font pack without the user's notebook images."""
import argparse,base64,hashlib,io,json,re,shutil,stat,tempfile
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED,ZipInfo
from fontTools.ttLib import TTFont
from integrate import FILENAME,FAMILY,SKILL,OLD

KIT='Boichitro-Notebook-Hand-2.zip'
MEMBERS={FILENAME,'Try-the-font.html','Before-and-after.png','Readme.txt','Font-notes.txt','Glyph-sources.json','OFL.txt','SHA256SUMS.txt'}

def digest(b):return hashlib.sha256(b).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8'))

def verify_archive(zpath,source=None,extract=None):
    with ZipFile(zpath) as z:
        info=z.infolist();names=[i.filename for i in info]
        if set(names)!=MEMBERS or len(names)!=len(MEMBERS):raise ValueError('unexpected archive members')
        if any(stat.S_ISLNK(i.external_attr>>16) or i.is_dir() for i in info) or z.testzip():raise ValueError('invalid ZIP entries')
        data={n:z.read(n) for n in names};sums={line.split('  ',1)[1]:line.split('  ',1)[0] for line in data['SHA256SUMS.txt'].decode('ascii').splitlines()}
        assert sums=={n:digest(b) for n,b in data.items() if n!='SHA256SUMS.txt'}
        if source is not None:assert all(b==(source/n).read_bytes() for n,b in data.items())
        page=data['Try-the-font.html'].decode('utf-8');match=re.search(r'data:font/ttf;base64,([A-Za-z0-9+/=]+)',page)
        if match is None or base64.b64decode(match[1],validate=True)!=data[FILENAME]:raise ValueError('tester does not embed the shipped font')
        assert 'http://' not in page and 'https://' not in page and 'contenteditable' in page
        lic=data['OFL.txt'].decode('utf-8');cv=json.loads(data['Glyph-sources.json']);assert cv['font_sha256']==digest(data[FILENAME]);assert cv['scope_count']==sum(cv['scope_counts'].values())
        with TTFont(io.BytesIO(data[FILENAME])) as f:
            assert f['OS/2'].fsType==0 and float(f['head'].fontRevision)==2.0 and f['name'].getBestFamilyName()==FAMILY
            assert f['name'].getDebugName(6)=='BoichitroNotebookHand2-Regular' and f['name'].getDebugName(13)==lic and 'SIL OPEN FONT LICENSE' in lic and 'Copyright' in lic
            assert f['name'].getDebugName(0) and all(k in f for k in ('GSUB','GPOS','GDEF'))
        if extract is not None:
            extract.mkdir(exist_ok=False,parents=True)
            for n,b in data.items():(extract/n).write_bytes(b)
        return {n:len(data[n]) for n in sorted(names)}

def publish(build,photo_folder,dest):
    if dest.exists():raise FileExistsError('Use a fresh output directory: '+str(dest))
    c,a,s,w=[load(build/n) for n in ('coverage.json','audit.json','shaping.json','notebook-words.json')];p=load(photo_folder/'photo.json')
    assert a['passed'] and s['passed'] and w['passed'] and not a['errors'] and not w['still_print'] and a['scope_count']==c['scope_count'] and len(c['glyphs'])==c['glyph_count'] and c['font_sha256']==digest((build/FILENAME).read_bytes())
    assert c['previous_sha256']==digest((OLD/'BoichitroNotebookHand-Regular.ttf').read_bytes());oldcover=load(OLD/'Working materials/coverage.json');oldnames={x['glyph'] for x in oldcover['changed']};assert set(a['v1_direct'])==oldnames
    counts=c['all_counts'];scope=c['scope_counts'];new_source=[r for r in p['glyphs'] if r['status']=='new-photo'];parts=[r for r in p['glyphs'] if r['status']=='photo-derived'];assert counts['new-photo']==len(new_source)
    dest.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix='.font-stage-') as tmp:
        stage=Path(tmp)/'content';stage.mkdir()
        for n in (FILENAME,'Try-the-font.html','Before-and-after.png','Notebook-comparison.png'):shutil.copyfile(build/n,stage/n)
        shutil.copyfile(SKILL/'assets/bengali/OFL.txt',stage/'OFL.txt');shutil.copyfile(build/'coverage.json',stage/'Glyph-sources.json')
        readme=f'''Boichitro Notebook Hand 2 • Regular 2.000
বাংলা হাতের লেখার ফন্ট — দ্বিতীয় সংস্করণ

TRY BEFORE INSTALLING
Extract the ZIP, then open Try-the-font.html in a modern browser. Select the sample and type or paste Bengali. No installation or internet is needed. The page embeds this exact TTF; typed text is not sent anywhere.

INSTALL ON WINDOWS
Right-click {FILENAME} → Install. Reopen Word or the writing app, select “{FAMILY}”, and type with a Unicode Bengali keyboard (for example, Avro in Unicode mode). In Windows 11, Install may be under “Show more options”. The first version can remain installed. Existing documents keep their old family until you select the new one.

MACOS
Double-click the TTF → Install in Font Book. Select the new family in a Bengali-shaping-aware application. This is a font, not an IME or a legacy ANSI/Bijoy converter.

WHAT CHANGED
Try: হয়েছে, পৃথক, অপরূপ, জনগোষ্ঠী, অঞ্চল, সমুদ্র, সমভূমি, স্রোত, স্মিথ, ০১২৩৪৫৬৭৮৯.
The blue notebook handwriting supplies the directly traced forms. Where the page does not show a usable form, the font reuses handwriting components or adapts a conventional shape to the pen style. In particular, the ten Bengali digits are estimates, not a record of how this writer actually wrote numbers. Font-notes.txt explains the distinction; Before-and-after.png compares the actual fonts.

SHARING
Keep OFL.txt with the font (SIL Open Font License 1.1). Based on Noto Sans Bengali Regular 2.002; copyright and license are retained in the font. No original photo or notebook crop is included in this ZIP.
'''
        (stage/'Readme.txt').write_text(readme,encoding='utf-8')
        lines=[FAMILY+' — what is traced, adapted or reconstructed','',f"{counts['v1-photo']} original directly traced glyphs kept unchanged (including comma and hyphen).",f"{counts['new-photo']} additional whole shapes traced from the page:"]
        lines.extend(f"  {r['label']}   ←   {r['word']}  [{r['glyph']}]" for r in new_source)
        lines+=['',f"{counts['photo-derived']} adapted glyphs: {len(parts)} shapes/dots recovered from joins or other letters on the page, plus {counts['photo-derived']-len(parts)} transfers or assemblies from genuine pen components. These are not counted as whole directly witnessed glyphs.", '  Examples: the দ্র in সমুদ্র, the স্ম in স্মিথ, the shorter ঈ-কার in জনগোষ্ঠী; ঔ combines the photographed ও body with the rising stroke of ঐ. The double danda ॥ repeats the traced single danda ।.',f"{counts['style-matched']} reconstructed shapes: conventional letter, number or conjunct frames adjusted to directional stroke thickness, pressure variation and the bending of the pen line measured from the photo-derived font.",f"{counts['component-built']} composite glyphs use existing OpenType placements of the new or preserved component shapes. They are not additional photo samples.",'',f"Scope: {c['scope_count']} visible Bengali-script glyphs and shared danda signs, including contextual substitutions and composites, not {c['scope_count']} alphabet letters. All differ visibly from the unmodified base at 96 px. Relative to the first font, {c['effective_differences_from_v1']} now have different effective outlines.",f"The remaining {c['glyph_count']-c['scope_count']} out-of-scope glyphs/controls behave as in v1; two of those are the original photo-traced comma and hyphen. Latin letters are not a target. The first font and every one of its {counts['v1-photo']} native photographic records were preserved.",'',f"Page-level check: {len(w['original_print_forms'])} print forms, found in {len(w['words'])} tested words in v1, now all use direct or photo-derived shapes. Every tested word renders differently with no change in its shaping sequence or placement.",f"HarfBuzz: {a['shaping']['cases']} inputs kept glyph IDs, clusters, advances and mark offsets, including {a['shaping']['two_consonant_cases']} consonant pairs. Additional focused shaping cases: {len(s['cases'])}; normalization pairs: {len(s['normalization']['pairs'])}. GSUB, GPOS, GDEF and cmap kept intact.",'Tests confirm working text and changed outlines, not the author’s exact writing of absent forms. Overall spacing still follows the base font.','',f"Base: Noto Sans Bengali Regular 2.002 · SHA-256 {c['donor_sha256']}",f"TTF SHA-256 {c['font_sha256']}",'Redistributable under SIL OFL 1.1; see OFL.txt.']
        (stage/'Font-notes.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
        (stage/'SHA256SUMS.txt').write_text(''.join(digest((stage/n).read_bytes())+'  '+n+'\n' for n in sorted(MEMBERS-{'SHA256SUMS.txt'})),encoding='ascii')
        priv=stage/'Working materials';priv.mkdir();shutil.copytree(photo_folder,priv/'Photo adaptations');
        for name in ('pen-profile.json','audit.json','notebook-words.json','shaping.json','shaping.png'):shutil.copyfile(build/name,priv/name)
        with ZipFile(stage/KIT,'x',compression=ZIP_DEFLATED,compresslevel=9) as z:
            for n in sorted(MEMBERS):
                entry=ZipInfo(n,(1980,1,1,0,0,0));entry.create_system=3;entry.external_attr=0o100644<<16;z.writestr(entry,(stage/n).read_bytes(),compress_type=ZIP_DEFLATED,compresslevel=9)
        assert verify_archive(stage/KIT,stage);stage.rename(dest)
    print('Published',dest,'archive SHA-256',digest((dest/KIT).read_bytes()))

if __name__=='__main__':
    ap=argparse.ArgumentParser();sub=ap.add_subparsers(dest='cmd',required=True);b=sub.add_parser('build');q=sub.add_parser('verify')
    for k in ('build','photos','out'):b.add_argument('--'+k,type=Path,required=True)
    q.add_argument('zip',type=Path);q.add_argument('--extract',type=Path);ar=ap.parse_args()
    if ar.cmd=='build':publish(ar.build,ar.photos,ar.out)
    else:print(json.dumps(verify_archive(ar.zip,extract=ar.extract),indent=2,ensure_ascii=False))
