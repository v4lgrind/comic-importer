from pathlib import Path
from comic_import.comicvine import Issue
from comic_import.matching import associate

def test_associate_by_number():
    issues = [Issue(10, "1", "A"), Issue(20, "2", "B")]
    a = associate([Path("X - 02 - B.cbr"), Path("X - 01 - A.cbr"), Path("X - 07.cbr")], issues)
    assert [x.issue.id if x.issue else None for x in a] == [20, 10, None]

def test_infinite_issue_number_does_not_crash():
    a = associate([Path("X - 01.cbr")], [Issue(1, "Infinity", None), Issue(2, "nan", None)])
    assert a[0].issue is None
