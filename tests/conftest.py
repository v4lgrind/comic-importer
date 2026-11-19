import io, subprocess, zipfile
from pathlib import Path
import img2pdf, pytest
from PIL import Image
from comic_import.config import SEVEN_ZIP


def _jpeg(i: int) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (40, 60), (i * 20 % 255, 80, 120)).save(buf, "JPEG")
    return buf.getvalue()


def _src_dir(tmp_path: Path) -> Path:
    d = tmp_path / "src"; d.mkdir(exist_ok=True)
    return d


@pytest.fixture
def make_cbz():
    def make(tmp_path: Path, n: int, name: str = "test.cbz") -> Path:
        p = _src_dir(tmp_path) / name
        with zipfile.ZipFile(p, "w") as z:
            for i in range(n):
                z.writestr(f"page-{i:03d}.jpg", _jpeg(i))
        return p
    return make


@pytest.fixture
def make_cb7():
    def make(tmp_path: Path, n: int, name: str = "test.cb7") -> Path:
        pages = tmp_path / "cb7pages"; pages.mkdir()
        for i in range(n):
            (pages / f"page-{i:03d}.jpg").write_bytes(_jpeg(i))
        p = _src_dir(tmp_path) / name
        subprocess.run([str(SEVEN_ZIP), "a", "-t7z", str(p), "./*"], cwd=pages, check=True, capture_output=True)
        return p
    return make


@pytest.fixture
def make_pdf():
    def make(tmp_path: Path, n: int, name: str = "test.pdf") -> Path:
        p = _src_dir(tmp_path) / name
        p.write_bytes(img2pdf.convert([_jpeg(i) for i in range(n)]))
        return p
    return make


GCD_SCHEMA = """
create table stddata_language (id integer primary key, code text);
create table gcd_publisher (id integer primary key, name text);
create table gcd_series (id integer primary key, name text, year_began integer, publisher_id integer,
  language_id integer, issue_count integer, deleted integer default 0);
create table gcd_issue (id integer primary key, number text, series_id integer, title text default '',
  key_date text default '', sort_code integer, valid_isbn text default '', barcode text default '',
  variant_of_id integer, deleted integer default 0);
create table gcd_reprint (id integer primary key, origin_id integer, target_id integer,
  origin_issue_id integer, target_issue_id integer);
create table gcd_story (id integer primary key, issue_id integer, type_id integer, deleted integer default 0);
create table gcd_story_credit (id integer primary key, story_id integer, creator_id integer,
  credit_type_id integer, deleted integer default 0);
create table gcd_creator_name_detail (id integer primary key, name text);
insert into stddata_language values (1, 'fr'), (2, 'en');
insert into gcd_publisher values (10, 'Urban Comics'), (20, 'DC');
insert into gcd_series values
  (1, 'Batman Metal', 2018, 10, 1, 6, 0),
  (2, 'Batman Death Metal', 2020, 10, 1, 11, 0),
  (3, 'Dark Nights: Metal', 2017, 20, 2, 7, 0),
  (4, 'Justice League - No Justice', 2019, 10, 1, 1, 0),
  (5, 'Batman Metal', 2018, 20, 2, 3, 0);
insert into gcd_issue (id, number, series_id, title, key_date, sort_code, valid_isbn, variant_of_id) values
  (101, '1', 1, 'La Forge', '2018-05-00', 1, '9791026813781', null),
  (102, '1', 1, '', '2018-05-00', 2, '', 101),
  (103, '2', 1, 'Les Chevaliers noirs', '2018-09-00', 3, '', null),
  (201, '1', 2, '', '2020-11-27', 1, '9791026822547', null),
  (202, '1 Megadeth Edition', 2, '', '2021-03-26', 2, '', null),
  (301, '1', 3, '', '2017-10-00', 1, '', null),
  (302, '2', 3, '', '2017-11-00', 2, '', null),
  (303, '1', 3, '', '2017-10-00', 3, '', 301),
  (401, '[nn]', 4, '', '2019-01-00', 1, '', null);
insert into gcd_story values (1, 301, 19, 0), (2, 302, 19, 0), (3, 301, 6, 0);
insert into gcd_reprint values (1, 1, null, 301, 101), (2, 2, null, 302, 101), (3, null, null, 303, 101);
insert into gcd_creator_name_detail values (1, 'Scott Snyder'), (2, 'Greg Capullo'), (3, 'Jock');
insert into gcd_story_credit values (1, 1, 1, 1, 0), (2, 1, 2, 7, 0), (3, 2, 1, 1, 0), (4, 3, 3, 2, 0);
"""


@pytest.fixture
def gcd_db(tmp_path):
    import sqlite3
    folder = tmp_path / "gcd"; folder.mkdir()
    path = folder / "2026-11-15.db"
    db = sqlite3.connect(path); db.executescript(GCD_SCHEMA); db.commit(); db.close()
    return path
