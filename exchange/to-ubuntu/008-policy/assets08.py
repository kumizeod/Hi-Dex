"""Download verified collision assets (about 8 MB) into a separate local directory.
Upstream projects retain their respective licenses. No access to a robot.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hashlib import sha256
from urllib.request import urlopen

BASE="https://raw.githubusercontent.com/"
FR3=BASE+"google-deepmind/mujoco_menagerie/75baad4273c9baa79bbafd158a96098831a96b3a/franka_fr3/"
REVO=BASE+"BrainCoTech/brainco-description/da568324b86b74538dd1e08479103faa90dd9647/revo2_system/"
SHA={
    "fr3.xml": "8a2d8fdc9dd73b1226ca34de5517e7c7eb08b850b68c3d36d9e93b1b183b9b86",
    "link0.stl": "dfc6d94330de8ddb005b311bfdba9f3b8e1aa7c256b71592ee7ff32cb9a9a5aa",
    "link1.stl": "e41a39a94108fcf56aacff603fc91ec80541f4c1af17b51a0de5617f5566e6d2",
    "link2.stl": "370f7605a0fae3529db169ded50f52f171024aa792d4d773bc84197301f6a039",
    "link3.stl": "0a8d638b9349c6c0eefc4e888636ac4838c4b27170f18a51699321118af709c1",
    "link4.stl": "0180ebb5772ec9840cb049750cffb29a9ddc90311752a16ea34757782ef9e48d",
    "link5.stl": "dd17e688c7870e722283525879643d53a74c0024d328b0e14b034b54c8b6c31a",
    "link6.stl": "20b768e99a0e0440b5754dcca108016434e57937cc356acd9c352ccd3cb27f77",
    "link7.stl": "92ac6afcf7574c034d3170d8a68e95ac9048ab9d0dd5bbd8311b86e551b9ab1c",
    "revo2_right.urdf": "351c81428cb9439176a1a237c633f8722a9746be765034a4c9a4f082220f0fea",
    "right_base_link.STL": "2754b59a9132a04a28cf5725d5478599218c9f7dd4b2e13329147e824211ec44",
    "right_index_distal_link.STL": "44d4b12f55e85baf77685443aa1f38ae521130a58f0b742920f2a99abc1a1efb",
    "right_index_proximal_link.STL": "94fdff414f1c29940495d1f0264a50621340cfc30f9b5365b3490d39ae367f2f",
    "right_index_touch_link.STL": "a7f7b054539a858173b3e002be2df5ebc60a3e3d8bdf38e32f490a1475809251",
    "right_middle_distal_link.STL": "8f11ee9addab1a1eab40fd765c21389e6f98397166ae5899dc83ddf66f871b3b",
    "right_middle_proximal_link.STL": "56d9f019bad093daf93a736596ab4e7d9b17fb3c79e2be4181d909958cf76a37",
    "right_middle_touch_link.STL": "1fdd83c56c7eccb38b1af2d75742f1681d6a4dff93e9f15a37173e22117fecf0",
    "right_pinky_distal_link.STL": "14c25fb57059978594ea518860522ae401e3a3602d6a39297c52807620e30bac",
    "right_pinky_proximal_link.STL": "1a4ba525880efd4da2bcdfd5d2d69a684a02f8c7c01f8e185adf23f47469d0f4",
    "right_pinky_touch_link.STL": "96ed796046634fead6ac789be979e3b013c3a6d32ba866a31ea92f7c3ebf19ee",
    "right_ring_distal_link.STL": "40acf67de96d432bbbc0a3eda7bbb292cbd2ea0c5f0c78a9b299cf360f3a9f07",
    "right_ring_proximal_link.STL": "89c64252e891bc91567241b74de18d986e20e4e57d74cd10289d7171f6c57dc6",
    "right_ring_touch_link.STL": "f9c0ac36994b014d25b7d5c292cbd39192e5146c8961ded1e8a9702e2d4e62c2",
    "right_thumb_distal_link.STL": "f489da4e47935510ffba42016052318f123ef07360fdbbfaadcb0f7d8ddbe28f",
    "right_thumb_metacarpal_link.STL": "15464fa122dddc49a56462898777e9e407f22b81abb03d10aba0d95f8fefc83a",
    "right_thumb_proximal_link.STL": "17d6f8575ffdc49fd0c8a4525650180a6806ee3fc0a6485f0610040010aeed34",
    "right_thumb_touch_link.STL": "184c29c27b46ea21df210a13af795c49569fcc1b36cd8b8ebe5aa66b4a0f5612"
}


def url(name):
    if name=="fr3.xml":return FR3+name
    if name.endswith(".stl"):return FR3+"assets/"+name
    if name.endswith(".urdf"):return REVO+"urdf/"+name
    return REVO+"meshes/hands/collision/right/"+name


def download(folder,check=False):
    folder.mkdir(parents=True,exist_ok=True)
    def fetch(name):
        p=folder/name
        if p.exists() or check:
            data=p.read_bytes()
        else:
            with urlopen(url(name),timeout=35) as f:
                data=f.read(5000000)
        if name.endswith(".urdf"):
            data=data.rstrip(b"\r\n")+b"\n"
        if sha256(data).hexdigest()!=SHA[name]:
            raise ValueError("Asset mismatch, inspect "+name)
        if not p.exists():
            with p.open("xb") as f:f.write(data)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch,SHA))
    print("OK",len(SHA),"assets")


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("folder",type=Path)
    a.add_argument("--check",action="store_true")
    args=a.parse_args()
    download(args.folder,args.check)
