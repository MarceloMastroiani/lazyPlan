from lazyplan import folders, github, slugs


def test_folders_y_github_comparten_el_mismo_slug():
    title = "Mi Proyecto_Ñandú! 2026"

    assert folders.to_slug is slugs.to_slug
    assert github.to_slug is slugs.to_slug
    assert folders.to_slug(title) == github.to_slug(title)
    assert folders.to_slug(title) == "mi-proyecto-ñandú-2026"


def test_slug_vacio_usa_fallback():
    assert slugs.to_slug("   !!!   ") == "mi-proyecto"
